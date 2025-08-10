import os
import datetime
import time
from packages import *

dotenv.load_dotenv("../config/.env")
PERSONID_TIMESHIFTS = os.getenv("PERSONID_TIMESHIFTS")
CAPSULE_BEDMASTER_COMBINED_PERSON_MAP_PATH = os.getenv("CAPSULE_BEDMASTER_COMBINED_PERSON_MAP_PATH")
OUTPUT_DIR = os.getenv("OUTPUT_DIR")

def fill_gaps_fast(time_array, value_array, samples_per_ts, interval=0.25):
    start_time = time_array[0]
    end_time = time_array[-1]
    expected_times = np.arange(start_time, end_time + interval, interval)
    
    filled_time_array = np.full_like(expected_times, np.nan, dtype=float)
    total_samples = np.sum(samples_per_ts)
    
    # Check for data consistency
    if total_samples != len(value_array):
        print(f"Warning: Sum of samples_per_ts ({total_samples}) doesn't match length of value_array ({len(value_array)})")
        total_samples = len(value_array)  # Use the actual length of value_array
    
    filled_value_array = np.full(total_samples, -999999, dtype=np.float64)
    
    # Create a mask for existing times
    time_mask = np.isin(expected_times, time_array)
    filled_time_array[time_mask] = expected_times[time_mask]
    
    # Calculate cumulative sum of samples_per_ts
    cumulative_samples = np.cumsum(samples_per_ts)
    
    # Create index arrays for filling
    start_indices = np.zeros(len(time_array), dtype=int)
    start_indices[1:] = cumulative_samples[:-1]
    end_indices = cumulative_samples
    
    # Adjust end_indices if necessary
    if end_indices[-1] > len(value_array):
        print(f"Warning: Adjusting end_indices to match value_array length")
        end_indices = np.minimum(end_indices, len(value_array))
    
    # Fill the value array
    for i, (start, end) in enumerate(zip(start_indices, end_indices)):
        if i < len(time_mask) and time_mask[i]:
            filled_value_array[start:end] = value_array[start:end]
    
    return filled_time_array, filled_value_array

# Function to load CSV into a dictionary (Personid -> Days Shifted) 
def load_shift_days(csv_file=PERSONID_TIMESHIFTS): 
    shift_days_dict = {} 
    with open(csv_file, mode='r') as file: 
        reader = csv.DictReader(file) 
        for row in reader: 
            shift_days_dict[int(row['Personid'])] = int(row['Days Shifted']) 
    return shift_days_dict 

# Function to get days_to_shift from the dictionary based on id 
def get_days_to_shift_from_dict(id, shift_days_dict): 
    if id in shift_days_dict: 
        return shift_days_dict[id] 
    else: 
        raise ValueError(f"No matching id {id} found in the dictionary") 
    return ''

def shift_date(iso_datetime, id, shift_days_dict): 

    # Get the current time with timezone info
    local_time = datetime.now().astimezone()

    # Get the timezone identifier
    local_tz = get_localzone()
    local_tz_str = str(local_tz)

    original_date = datetime.fromisoformat(iso_datetime) 


    # Get days_to_sohift from dictionary 
    days_to_shift = get_days_to_shift_from_dict(id, shift_days_dict) 
    
    # Shift the date 
    shifted_utc = original_date - timedelta(days=abs(days_to_shift)) 
    local_tz = pytz.timezone(local_tz_str) 

     
    #Transform the shifted date back to local time 
    shifted_date = shifted_utc.astimezone(local_tz) 
    
    # Adjust time to match original time exactly 
    shifted_date_corrected = shifted_date.replace( 
    hour=original_date.hour,  
    minute=original_date.minute,  
    second=original_date.second,  
    microsecond=original_date.microsecond) 
    
    return shifted_date_corrected.isoformat()

# Load CSV into dictionary once 
shift_days_dict = load_shift_days() 

waveform_file_data = pd.read_csv(CAPSULE_BEDMASTER_COMBINED_PERSON_MAP_PATH)
personid_dict = dict(zip(waveform_file_data["FILE_PATH"], waveform_file_data["PERSONID"]))

waveform_file_paths = personid_dict.keys()

# Load CSV into dictionary once 
shift_days_dict = load_shift_days() 

def convert_unix_to_datetime(unix_time):
    # Get the local timezone
    local_tz = get_localzone()
    
    # Convert Unix time to Python datetime object
    dt_object = datetime.fromtimestamp(unix_time, tz=pytz.utc)
    
    # Localize the datetime object to the local timezone
    dt_object = dt_object.astimezone(local_tz)
    
    # Format the datetime object to ISO 8601:2022 format
    iso_format = dt_object.isoformat()
    return iso_format

# Example usage
# unix_time = datetime.now().timestamp()
# iso_time = convert_unix_to_datetime(unix_time)
# print(iso_time)

def iso8601_to_yyyymmdd(iso_string):
    iso_string = str(iso_string)
    # Parse the ISO 8601 string to a datetime object
    dt_object = datetime.fromisoformat(iso_string)
    
    # Format the datetime object to YYYYMMDD
    yyyymmdd = dt_object.strftime('%Y%m%d')
    
    return yyyymmdd

def revised_update_data_map(csv_file_path, data,task):

    # Writing to csv file.
    with open(csv_file_path, task, newline='') as file:
        writer = csv.writer(file)
        for row in data:
            writer.writerow(row)

# data_values = [['Filename', 'New_Filename', 'PersonID', 'Date_Start','Time_Start','Duration']]
# revised_update_data_map(data_mapping_csv, data_values,'w')         

def read_last_file_added(csv_file_path):
    # Load the CSV file
    df = pd.read_csv(csv_file_path)
    # Get the last row of a specific column
    last_row_value = df['Filename'].iloc[-1]
    return last_row_value

waveform_file_paths = list(waveform_file_paths)

def convert_hdf5_to_wfdb(hdf5_file:str, output_directory:str):
    # Open the HDF5 file
    personid = personid_dict[hdf5_file]
    processed_waveform = 1
    waveforms_to_process = ['i', 'ii', 'iii', 'v']
    
    with h5py.File(hdf5_file, 'r') as f:
        
        waveform_names = []
        units = []
        
        for waveform_name in f[f'bedmaster/waveforms']:

            if waveform_name in waveforms_to_process:
                waveform_names.append(waveform_name)
                
                # Get attributes - scale factor, units
                waveform_group = f[f'bedmaster/waveforms/{waveform_name}']
                units.append(waveform_group.attrs['units'])
                scale_factor = waveform_group.attrs['scale_factor']
                
                # Get sampling_freq
                sampling_freq = waveform_group['sample_freq'][:][0]
                sampling_freq = sampling_freq[0]
                
                # Get waveform values, times and multiply values by scale_factor
                waveform_values = f['bedmaster']['waveforms'][waveform_name]['value'][:] * scale_factor
                waveform_time = f['bedmaster']['waveforms'][waveform_name]['time'][:]
                samples_per_ts = waveform_group['samples_per_ts'][:]
                
                # Fill gaps with -99999
                filled_time_array, filled_value_array = fill_gaps_fast(waveform_time, waveform_values, samples_per_ts)
                filled_value_array = filled_value_array.astype(np.float64)

                # Get time shift and duration
                time_start = waveform_time[0]
                time_end = waveform_time[-1]

                dur = time_end - time_start
                dur = int(dur / 1000)

                time_start_converted = convert_unix_to_datetime(time_start)

                time_start_shifted = shift_date(time_start_converted, personid, shift_days_dict)

                time_start_str = iso8601_to_yyyymmdd(time_start_shifted)
                
                # Initialize converted file name
                new_filename = '{}_{}_{}_0{}'.format(personid, time_start_str, dur, processed_waveform)


                # Combine the filled values into a multi-dimensional array
                if processed_waveform > 1:
                    waveform_data = np.column_stack((waveform_data, filled_value_array))
                else:
                    waveform_data = filled_value_array
                    
                processed_waveform += 1

        # Check for NaN or Inf values
        # if np.any(np.isnan(waveform_data)) or np.any(np.isinf(waveform_data)):
        #     print("Array contains NaN or Inf values")
        
        # print("Min value in Channel 0:", np.min(waveform_data[:, 0]))
        # print("Max value in Channel 0:", np.max(waveform_data[:, 0]))
        
        waveform_data = waveform_data.astype(np.float32)
        
        # Write the waveform data to a WFDB file
        wfdb.wrsamp(new_filename, 
                    fs=sampling_freq, 
                    units=units, 
                    sig_name=waveform_names, 
                    p_signal=waveform_data, 
                    adc_gain = [200] * len(waveform_names), # assume 200 if missing
                    baseline = [0] * len(waveform_names),
                    fmt= ['32']*len(waveform_names),
                    write_dir=output_directory)
        
    return new_filename, personid, time_start_str, dur

def process_hdf5_files(waveform_file_names, OUTPUT_DIR):
    processed_count = 0
#     last_row_value = read_last_file_added()

    # iterate over the provided waveform file names
    for waveform_file_path in waveform_file_names:
        if waveform_file_path.endswith('.hd5'):
            try:
                filename = os.path.basename(waveform_file_path)
                new_filename, personid,time_start_converted, dur = convert_hdf5_to_wfdb(waveform_file_path, OUTPUT_DIR)
                print('New Filename', new_filename, 'completed.')
                data_values = [[filename, new_filename,personid,time_start_converted,dur]]
                revised_update_data_map(data_values,'a')
                processed_count +=1
                
            except Exception as e:
                print(e)
                print('Error with file:', waveform_file_path)
                continue