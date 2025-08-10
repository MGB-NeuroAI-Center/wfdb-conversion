from packages import *
import util_funcs as utl
import os

pr_all = False
if pr_all:
    pd.set_option('display.max_rows', None)
    np.set_printoptions(suppress=True, formatter={'float_kind':'{:0.2f}'.format})

#-parquet file class type----------------------------------------------------------------------------------------------#

class ParquetFile:
    '''
    Attributes
    -
    dataframe: pandas.DataFrame
        Whole Capsule Parquet file rewritten into dataframe
    f_dim: tuple
        Rows and columns in dataframe
    col_ids: list
        Column labels in dataframe
    ch_ids: numpy.ndarray
        Channel names in dataframe
    t0: datetime.datetime
        Earliest known recording time, from 'StartTime' dataframe column
    subdf_dict: dict
        Contains various data attributes as clusters by 'ChannelID',\n
        Index using the following format: <class-obj-name>.subdf_dict['<val-ch-id>']['<attribute>']\n
        1. neurontime: class, pandas.core.series.Series\n
        2. measurementtime: class, pandas.core.series.Series \n
        3. starttime: class, pandas.core.series.Series \n
        4. endtime: class, pandas.core.series.Series\n
        5. ti: class, datetime.datetime\n
        6. tf: class, datetime.datetime\n
        7. fs: class, pandas.core.series.Series\n
        8. bits: list\n
        9. data: numpy.ndarray\n
    Methods
    -
    dim_handling

    '''
    def __init__(self, dataframe:pd.DataFrame):

        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError("input must be a pandas DataFrame")
        
        self.dataframe = dataframe
        self.f_dim = dataframe.shape
        self.col_ids = self.dataframe.columns.tolist()
        self.ch_ids = np.sort(self.dataframe['ChannelID'].unique())
        self.t0 = min(self.dataframe['StartTime']).to_pydatetime()
        self.grp_data = self.dataframe.groupby(by='ChannelID',dropna=True)
        self.dev = self.dataframe['DeviceAttributes'].unique() # assumes 1 device

        # init
        fmt_map = {'int16':'16','int24':'24','int32':'32'}
        self.subdf_dict = {}
        self.bits = []
        self.datalen = []
        self.fill_val = -999999 # for padding and missing

        for ch_id, subdf in self.grp_data:

            subdf = subdf.sort_values(axis=0,
                                      ascending=True,
                                      inplace=False,
                                      kind='quicksort',
                                      by='StartTime')
            self.st_et_1ch, self.win_1seg, self.win_bw, self.avg_fs = self.win_ops(data_1ch=subdf)
            miss_ser = self.t_fix(data_1ch = subdf)

            if type(miss_ser) == pd.DataFrame: # if not empty
                self.data_new, self.data_len = self.nan_fill(fill=miss_ser)
                self.data = np.concatenate(self.data_new['Data'].tolist())
            else:
                self.data = np.concatenate(subdf['Data'].apply(lambda x: np.array(list(map(float,x.split(","))))).to_numpy())
                self.data_len = len(self.data)
    
            self.subdf_dict[ch_id] = {
                'neurontime': subdf['NeuronTime'],
                'measurementtime': subdf['MeasurementTime'],
                'starttime': subdf['StartTime'],
                'endtime': subdf['EndTime'],
                'ti': min(subdf['StartTime']).to_pydatetime(),
                'tf': max(subdf['EndTime']).to_pydatetime(),
                'fs': subdf['SampleRate'],
                'bits': [fmt_map.get(bit,bit) for bit in np.unique(ar=subdf['DataType'].values)],
                'data': self.data, # str series -> arr
                # 'messages': ...
            }
            self.datalen.append(self.subdf_dict[ch_id]['data'].shape[0])
            self.bits.append(self.subdf_dict[ch_id]['bits'])
        self.bits = [bit[0] for bit in self.bits] # assumes 1 unique val, else pick 1st
    


    # methods
    def win_ops(self, data_1ch: pd.DataFrame)-> pd.Series:
        cols = ['StartTime', 'EndTime', 'SampleRate', 'Data', 'DataLen']
        subdf_cols = [data_1ch[col] for col in cols] # list
        avg_fs = round(1/(np.mean([float(x) for x in data_1ch['SampleRate'].to_numpy()])/1000),ndigits=2)
        st_et_1ch = pd.concat(objs=subdf_cols,
                              axis=1,
                              keys=cols)
        win_bw = (st_et_1ch['StartTime'].shift(-1)-st_et_1ch['EndTime']).dt.total_seconds() # between segments
        win_1seg = (st_et_1ch['EndTime']-st_et_1ch['StartTime']).dt.total_seconds() # whole intervals
        return st_et_1ch, win_1seg, win_bw, avg_fs

    def t_fix(self, data_1ch: pd.DataFrame):
        win_bw = self.win_bw
        no_lap = ((win_bw > 0).sum()/(win_bw.shape[0]))*100
        yes_lap = (100-no_lap)
        # print(f'% of 2-segment overlaps and not: {yes_lap:.2f}% | {no_lap:.2f}%')
        mean_tseg = self.win_1seg.mean()
        data_1ch['BetweenSegments'] = win_bw
        data_1ch['TimingIssues'] = data_1ch.loc[:,'BetweenSegments'].apply(lambda x: 'overlap' if x < 0 else 
                                                                                     'gap' if 0 < x < mean_tseg else 
                                                                                     'missing' if x >= mean_tseg else
                                                                                     'normal')
        gap = (win_bw > 0).sum()/(win_bw.shape[0])*100 # metrics
        lap = (win_bw < 0).sum()/win_bw.shape[0]*100
        ok = (win_bw == 0).sum()/win_bw.shape[0]*100

        t_prob_dict = {'overlap':-1,'gap':-1,'missing':-1,'normal':-1}
        for key in t_prob_dict.keys():
            t_prob_dict[key] = int((data_1ch['TimingIssues'] == key).sum())
        if t_prob_dict['missing'] > 0:
            miss_mask = data_1ch['TimingIssues'] == 'missing' # boolean mask
            miss_ser = pd.DataFrame({'Indices': data_1ch.index[miss_mask],
                                    'BetweenSegments': data_1ch.loc[miss_mask,'BetweenSegments']})
            miss_ser['MissingSamples'] = round(miss_ser['BetweenSegments']*self.avg_fs)
            return miss_ser
        else:
            # print(f'no missing messages, gaps <= average time segment {mean_tseg}')
            return -1

    def nan_fill(self, fill:pd.Series)-> np.ndarray:
        cols = ['StartTime','EndTime','Data']
        data_1ch = self.st_et_1ch[cols].copy()

        ## insert empty check -> work with empty leads to subscriptable error
        data_1ch['Data'] = data_1ch['Data'].apply(lambda x: np.array(list(map(float,x.split(","))))) # conv: str -> arr
        data_1ch['BetweenSegments'] = self.win_bw

        miss_idx = fill['Indices'].to_list()
        data_miss = round(data_1ch['BetweenSegments'].loc[miss_idx]*self.avg_fs).astype(int) # num of fill vals
        data_miss = pd.Series([np.full((idx), self.fill_val) for idx in data_miss],index=miss_idx)
        data_miss_df = pd.DataFrame({'Data':data_miss.values},index=miss_idx) # filled
        data_new = data_1ch[['Data']] # og data vals
        data_dict = {'Data': data_new['Data'].tolist()} # df -> dict of lists

        idx_list = data_new.index.tolist()
        for idx in miss_idx:
            ins_pos = idx_list.index(idx) + 1 # for right after row with miss
            data_dict['Data'].insert(ins_pos, data_miss_df.loc[idx, 'Data'])
            idx_list.insert(ins_pos, idx + 0.5) # 0.5 for insert missings

        data_new = pd.DataFrame(data_dict, index=idx_list)
        data_new = data_new.reset_index(drop=True)
        data_len = sum(len(x) for x in data_new['Data'])
        return data_new, data_len

    def dim_handling(self,method:str)-> np.ndarray:
        if method == 'pad':
            max_datalen = max(self.datalen)
            sdata = np.zeros((max_datalen,len(self.ch_ids)))
            for id,ch in enumerate(self.ch_ids):
                if self.datalen[id] < max_datalen:
                    sdata[:,id] = np.pad(array=self.subdf_dict[f'{ch}']['data'],
                                         pad_width=(0,max_datalen-self.datalen[id]),
                                         mode='constant',
                                         constant_values=self.fill_val) # cast
                else:
                    sdata[:,id] = self.subdf_dict[f'{ch}']['data']
            return sdata

    def dev_id(self,devs_list:list)-> list:
        if len(self.dev) < 2:
            dev_name = self.dev[0].split(sep='_',maxsplit=1)[0]
            if dev_name in devs_list:
                return dev_name
        else:
            return print(f'total devices: {len(self.dev)}, must fix')        

#-callable functions---------------------------------------------------------------------------------------------------#

@utl.runtimes
def write_to_wfdb(fnew:str, fdata:pd.DataFrame, wr_path:str, chs:list, fs:float, comments:str)-> None:

    sdata = fdata.dim_handling(method='pad')
    if sdata.ndim <= 1:
        fdata = fdata.data[:,np.newaxis]

    f_wfdb = wfdb.wrsamp(record_name = fnew,
                         fs = fs,
                         units = ['uV' for _ in range(len(fdata.ch_ids))],
                         sig_name = chs, # channel ids col
                         p_signal = sdata, # data col
                         fmt = fdata.bits,
                         adc_gain = [200 for _ in range(len(fdata.ch_ids))], # assume 200 if missing
                         baseline = [0 for _ in range(len(fdata.ch_ids))],
                         # base_datetime = fdata.t0,
                         write_dir = wr_path,
                         comments = comments)
    return f_wfdb

def qualify_data(fdata:pd.DataFrame)-> None:
    return

def fs_calc(fdata:pd.DataFrame,method:str)-> float:
    fs_list = []
    if method == 'mean':
        for i in fdata.ch_ids:
            fs_conv = 1/(np.mean([float(x) for x in fdata.subdf_dict[f'{i}']['fs'].to_numpy()])/1000)
            fs_list.append(fs_conv)
        fs_avg = round(sum(fs_list)/len(fs_list),ndigits=3)
    return fs_avg

def dev_config(fdata:pd.DataFrame, ch:bool, dev_name:str|list):
    if ch == True:
        if dev_name == 'DatexA': # waveID 27
            ch_map = {'1':'ECG.1','2':'ECG.2','3':'ECG.3'}
            return [ch_map.get(ch,ch) for ch in fdata.ch_ids]
        elif dev_name == 'MarquetteA5':
            return
        elif dev_name == 'MasimoD': # waveID 51913
            ch_map = {'1':'EEG.L1','2':'EEG.L2','3':'EEG.R1','4':'EEG.R2','5':'EEG.L1-L2','6':'EEG.R1-R2'}
            return [ch_map.get(ch,ch) for ch in fdata.ch_ids]
    else:
        return fdata.ch_ids.tolist()

#-main call------------------------------------------------------------------------------------------------------------#

def main():
    # sandbox
    dotenv.load_dotenv("../config/.env")
    WFDB_CONVERTED_FILE1 = os.getenv("WFDB_CONVERTED_FILE1")      ## .dat WFDB-converted file
    WFDB_CONVERTED_FILE2 = os.getenv("WFDB_CONVERTED_FILE2") ## .dat WFDB-converted file

    READ_RAW_PARQUET_FILEPATH=os.getenv("READ_RAW_PARQUET_FILEPATH") ## raw .parquet filepath
    WRITE_FOLDERPATH_WFDB=os.getenv("WRITE_FOLDERPATH_WFDB") ## folder to deposit WFDB-converted files
    CONVERSION_READ_FILEPATH=os.getenv("CONVERSION_READ_FILEPATH") ## sample WFDB-converted file

    df = pd.read_parquet(path = READ_RAW_PARQUET_FILEPATH,
                         engine='fastparquet', # 'pyarrow'
                         columns = None,
                         filters = None)

    fdata = ParquetFile(df)

    utl.plotters(fdata=fdata, # curr 1ch-plt only
                 method=['st-et-cnct'],
                 channel='1',
                 display=False)
    fs_avg = fs_calc(fdata=fdata,method='mean')

    devs_list = ['DatexA','MarquetteA5','MasimoD']
    dev_name = fdata.dev_id(devs_list=devs_list)
    chs_og = dev_config(fdata=fdata, ch=True, dev_name=dev_name)

    write_to_wfdb(fnew='sample_file_wfdb2',
                  fdata=fdata,
                  wr_path=WRITE_FOLDERPATH_WFDB,
                  fs=fs_avg,
                  chs = chs_og,
                  comments=None)

    # qual check
    if filecmp.cmp(WFDB_CONVERTED_FILE1, WFDB_CONVERTED_FILE2):
        print("The files are identical.")
    else:
        print("The files are different.")

    # samp rd otpt
    rd_o = False
    if rd_o:
        sigs, fields = wfdb.rdsamp(record_name=CONVERSION_READ_FILEPATH,
                                sampfrom=0,
                                sampto=None,
                                return_res=32)
        hea = wfdb.rdheader(record_name=CONVERSION_READ_FILEPATH,
                            rd_segments=False)

if __name__=="__main__":
    main()