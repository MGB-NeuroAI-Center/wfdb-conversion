from packages import *
import os

#-functions------------------------------------------------------------------------------------------------------------#

def runtimes(func): # timetracking decorator

    def wrapper(*args, **kwargs):
        try:
            start = t.time()
            func_output = func(*args, **kwargs)
            print(f"--- {func.__name__:<30} successfully completed in: {t.time()-start:>8.4} seconds ---")
            return func_output
        except Exception as e:
            print(f"function did not complete, error: {e}")

    return wrapper

def monitor_resources(stop_event):
    with tqdm(total=100, desc='cpu%', position=1) as cpubar, tqdm(total=100, desc='ram%', position=0) as rambar:
        while not stop_event.is_set():
            rambar.n = psutil.virtual_memory().percent
            cpubar.n = psutil.cpu_percent(interval=0.5)
            rambar.refresh()
            cpubar.refresh()
            t.sleep(0.1)

@runtimes
def plotters(fdata:pd.DataFrame, method:list, channel:str, display:bool)-> None:
    '''
    Parameters
    -
    fdata: DataFrame
        contains original Capsule file waveform attributes
    method: list
        choose from:
            1. 'nt-vs-st'-- 'NeuronTime' vs 'StartTime'\n
            2. 'st-and-et'-- 'StartTime' and 'EndTime' concatenated\n
            3. 'st-et-cnct'-- 'StartTime' and 'EndTime' overlapped
    '''
    # error handling
    if not isinstance(method,list):
        raise TypeError(f"{method} is not a string/list entry, please retry")
    
    fdata_ch = fdata.subdf_dict[f'{channel}']
    methods = ['nt-vs-mt-vs-st','st-and-et','st-et-cnct']
    method_sel = [i for i in method if i in methods]



    if 'nt-vs-mt-vs-st' in method_sel:
        fig1, ax = plt.subplots(nrows=2,ncols=2,
                                sharex=False,sharey=False,
                                clear=True,
                                layout='tight')

        # og scatter
        ax[0,0].scatter(x=fdata_ch['neurontime'],y=fdata_ch['measurementtime'],
                        marker='.',
                        label=None)
        ax[0,0].plot([0, 1],[0, 1],
                     transform=ax[0,0].transAxes,
                     ls='--',c='red')
        ax[0,0].set_xlabel(f"NeuronTime")
        ax[0,0].set_ylabel(f"MeasurementTime")

        # residuals
        nmdiff = (fdata_ch['neurontime']-fdata_ch['measurementtime']).dt.total_seconds().to_numpy()
        ts = fdata_ch['starttime'].size
        tpts, step = np.linspace(start=0,stop=ts,num=ts,
                                 endpoint=True,
                                 retstep=True)
        ax[0,1].scatter(x=tpts,y=nmdiff,
                        marker='.',
                        label=None)
        xmin, xmax = ax[0,1].get_xlim()
        ax[0,1].hlines(y=0,xmin=xmin,xmax=xmax,
                       colors='red',linestyles='--',
                       label=None)
        ax[0,1].hlines(y=np.mean(nmdiff),xmin=xmin,xmax=xmax,
                       colors='red',linestyles='--',
                       label=None)
        ax[0,1].set_xlabel(f"Point Index (#)",fontsize=8)
        ax[0,1].set_ylabel(f"NeuronTime-MeasurementTime (sec)",fontsize=8)

        # og scatter
        ax[1,0].scatter(x=fdata_ch['starttime'],y=fdata_ch['neurontime'],
                        marker='.',
                        label=None)
        ax[1,0].plot([0, 1],[0, 1],
                     transform=ax[1,0].transAxes,
                     ls='--',c='red')
        ax[1,0].set_xlabel(f"StartTime (datetime)")
        ax[1,0].set_ylabel(f"NeuronTime (datetime)")

        # residuals
        nsdiff = (fdata_ch['neurontime']-fdata_ch['starttime']).dt.total_seconds().to_numpy()
        ax[1,1].scatter(x=tpts,y=nsdiff,
                        marker='.',
                        label=None)
        xmin, xmax = ax[1,1].get_xlim()
        ax[1,1].hlines(y=0,xmin=xmin,xmax=xmax,
                       colors='red',linestyles='--',
                       label=None)
        ax[1,1].hlines(y=np.mean(nsdiff),xmin=xmin,xmax=xmax,
                       colors='red',linestyles='--',
                       label=None)
        ax[1,1].set_xlabel(f"Point Index (#)",fontsize=8)
        ax[1,1].set_ylabel(f"StartTime-NeuronTime (sec)",fontsize=8)
        # print(f"all zeroes? --- {np.all(nsdiff==0)}")

    if 'st-and-et' in method_sel:
        fig2, ax = plt.subplots(nrows=1,ncols=3,
                                sharex=False,sharey=False,
                                clear=True,
                                layout='tight')

        # init
        st_et = pd.concat([fdata_ch['starttime'],fdata_ch['endtime']],
                          axis=1,
                          keys=['StartTime','EndTime'])
        st_et = st_et.sort_values(axis=0,
                                  ascending=True,
                                  inplace=False,
                                  kind='quicksort',
                                  by='StartTime') # sorted
        window_2seg = (st_et['StartTime']-st_et['EndTime'].shift(-1).dropna()).dt.total_seconds().dropna() # n-1, 2 segments

        ax[0].hist(x=window_2seg,bins=300,
                   range=None,
                   density=False,
                   weights=None,
                   cumulative=False,
                   bottom=None,
                   histtype='bar',
                   align='mid',
                   log=False,
                   label=None) # expect bimodal
        ax[0].set_xlabel(f"Frequency Count (#)")
        ax[0].set_ylabel(f"EndTime_n+1-StartTime_n (sec)")
        ax[0].set_title(f"Histogram of 2-Segment Interval Lengths")
        no_overlap = ((window_2seg < -7.5).sum()/(window_2seg.shape[0]))*100
        yes_overlap = (100-no_overlap)
        # print(f"% of 2-segment intervals WITHOUT overlap: {no_overlap:.2f}%")
        # print(f"% of 2-segment intervals WITH overlap: {yes_overlap:.2f}%")

        # id gaps and overlaps
        window_endbeg = (st_et['StartTime'].shift(-1)-st_et['EndTime'].dropna()).dt.total_seconds().dropna()
        ax[1].hist(x=window_endbeg,bins=300,
                   range=None,
                   density=False,
                   weights=None,
                   cumulative=False,
                   bottom=None,
                   histtype='bar',
                   align='mid',
                   log=False,
                   label=None) # expect bimodal
        ax[1].set_xlabel(f"Frequency Count (#)")
        ax[1].set_ylabel(f"StartTime_n+1-EndTime_n (sec)")
        ax[1].set_title(f"Histogram of Overlapping n and n+1 Interval Lengths")

        # count of gaps, overlaps, none
        gap = (window_endbeg > 0).sum()/(window_endbeg.shape[0])*100
        overlap = (window_endbeg < 0).sum()/window_endbeg.shape[0]*100
        no_issues = (window_endbeg == 0).sum()/window_endbeg.shape[0]*100
        # print(f"% of bridge intervals with gap: {gap:.2f}%")
        # print(f"% of bridge intervals with overlap: {overlap:.2f}%")
        # print(f"% of bridge intervals with no issues: {no_issues:.2f}%")
        t_issues = ['Overlaps','Gaps','Nones']
        issue_freq = [(window_endbeg<0).sum(), (window_endbeg>0).sum(), (window_endbeg == 0).sum()]
        ax[2].bar(x=t_issues,height=issue_freq,
                  width=0.2,
                  bottom=0,
                  align='center')
        ax[2].set_xlabel(f"Timing Issues")
        ax[2].set_ylabel(f"Frequency Count (#)")
        ax[2].set_title(f"Bar Chart of Timing Issues Encountered")

    if 'st-et-cnct' in method_sel:
        fig3, ax = plt.subplots(nrows=1,ncols=2,
                                sharex=False,sharey=False,
                                clear=True,
                                layout='tight')

        data_chs = fdata.dataframe.groupby(by='ChannelID',dropna=True)
        data_1ch = data_chs.get_group(f"{channel}") # dataframe type

        st_et_1ch = pd.concat([data_1ch['StartTime'],data_1ch['EndTime'],data_1ch['SampleRate'],data_1ch['Data'],data_1ch['DataLen']],
                              axis=1,
                              keys=['StartTime','EndTime','SampleRate','Data','DataLen'])
        st_et_1ch = st_et_1ch.sort_values(axis=0,
                                          ascending=True,
                                          inplace=False,
                                          kind='quicksort',
                                          by='StartTime') # sorted
        # window_1seg = (st_et_1ch['StartTime']-st_et_1ch['EndTime']).dt.total_seconds().dropna()
        window_endbeg = (st_et_1ch['StartTime'].shift(-1)-st_et_1ch['EndTime'].dropna()).dt.total_seconds().dropna()

        ### add check for if segments overlap

        seg1 = 10
        seg2 = seg1+1
        window_seg1 = [float(x) for x in st_et_1ch['Data'].iloc[seg1].split(",")]
        window_seg2 = [float(x) for x in st_et_1ch['Data'].iloc[seg2].split(",")]
        overlap1 = float(window_endbeg.iloc[seg1])
        fs_seg1 = float(st_et_1ch['SampleRate'].iloc[seg1])
        trunc_samps = round(abs(overlap1*(1/(fs_seg1/1000))))
        window_sseg1 = window_seg1[-trunc_samps:]
        window_sseg2 = window_seg2[:trunc_samps]

        ts = len(window_seg1) + len(window_seg2)
        tpts, step = np.linspace(start=0,stop=ts,num=ts,
                                 endpoint=True,
                                 retstep=True)
        ax[0].plot(tpts[:len(window_seg1)],window_seg1,
                   marker='.',ls='--',
                   label=None)
        ax[0].plot(tpts[-len(window_seg2):],window_seg2,
                   marker='.',ls='--',
                   label=None)
        ax[0].set_xlabel(f"Point Index (#)")
        ax[0].set_ylabel(f"Data Values")
        ax[0].set_title(f"Connected nth and (n+1)th Messages {seg1} and {seg2}, Channel {channel}")

        if trunc_samps > 0:
            ts = len(window_sseg1)
            tpts, step = np.linspace(start=0,
                                    stop=ts,
                                    num=ts,
                                    endpoint=True,retstep=True)
            ax[1].plot(tpts,window_sseg1,
                    marker='.',ls='--',
                    label=None)
            ax[1].plot(tpts,window_sseg2,
                    marker='.',ls='--',
                    label=None)
            ax[1].set_xlabel(f"Point Index (#)")
            ax[1].set_ylabel(f"Data Values")
            ax[1].set_title(f"Overlapping nth and (n+1)th Messages {seg1} and {seg2}, Channel {channel}")
        else:
            ax[1].set_title(f"No Overlap Detected Between {seg1} and {seg2}")

    if display==True:
        plt.show()