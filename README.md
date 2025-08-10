# WFDB Conversion

## Description
This project provides tools for converting waveform data stored in Parquet and HDF5 formats into WFDB format for CHoRUS data centralization. It includes support for shifting timestamps for de-identification, handling device-specific metadata, and validating data continuity.

## Table of Contents
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Configuration](#configuration)
- [Contributing](#contributing)
- [License](#license)

## Prerequisites
- **Python** 3.8+
- **fastparquet**, **h5py**, **wfdb**, **tzlocal**, **pytz**
- `.env` configuration file with data paths
- Recommended: **Jupyter Notebook**, **VSCode**

## Installation

### Setup Instructions
1. Clone the repository
   ```bash
   git clone https://github.com/MGB-NeuroAI-Center/wfdb-conversion.git
   cd wfdb-conversion
   ```

2. Create virtual environment
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. Install dependencies
   ```bash
   pip install -r config/requirements.txt
   ```

4. Set environment variables
   - Copy `.env.example` to `.env` and set variables such as:
     - `FOLDER_PATH_MAC`, `NEW_FOLDER_PATH_MAC`
     - `PERSONID_TIMESHIFTS`, `OUTPUT_DIR`
     - `CAPSULE_BEDMASTER_COMBINED_PERSON_MAP_PATH`

## Usage

### Quick Start

#### 1. Parquet to WFDB
```bash
jupyter notebook src/conversion_setup.ipynb
```
Call:
```python
process_parquet_files(FOLDER_PATH, NEW_FOLDER_PATH, personid_dict, waveform_file_paths)
```

#### 2. HDF5 to WFDB
```bash
python src/hdf5_to_wfdb_conversion.py
```
Call:
```python
process_hdf5_files(waveform_file_paths, OUTPUT_DIR)
```

### Common Use Cases

#### Use Case 1: Time Shift by Patient ID
```python
shift_date(iso_datetime="2023-01-01T10:00:00", id=12345, shift_days_dict=load_shift_days())
```

#### Use Case 2: Convert Parquet to Padded WFDB Format
```python
write_to_wfdb(fnew, fdata, wr_path, fs, chs, comments)
```

## Project Structure
```
wfdb-conversion/
├── config/
│   ├── .env.example                # Environment configuration template
│   └── requirements.txt            # Project dependencies
├── src/
│   ├── conversion_setup.ipynb      # Workflow orchestration and time shifting
│   ├── hdf5_to_wfdb_conversion.py  # Converts HDF5 waveforms to WFDB format
│   ├── parq_to_wfdb_conversion.py  # Converts Parquet waveforms to WFDB format
│   ├── util_funcs.py               # Utility functions and monitoring
│   └── packages.py                 # Core imports and shared modules
├── LICENSE
├── README.md
└── .gitignore
```

## Configuration

### Environment Variables
Set up environment variables by creating a .env file based on the provided .env.example file.

## Data Requirements

### Input Format
- `.parquet` or `.hd5` files with waveform and metadata columns
- Parquet schema expected: `ChannelID`, `StartTime`, `EndTime`, `SampleRate`, `Data`, `DataType`

### Output Format
- WFDB `.dat`, `.hea` files per patient-time combination
- Metadata CSV file logging original and new file names


## Contributing
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/new-feature`)
3. Commit your changes (`git commit -m 'Add new feature'`)
4. Push to the branch (`git push origin feature/new-feature`)
5. Open a Pull Request

### Contribution Guidelines
- Document all data processing logic
- Use environment variables for file paths
- Validate generated WFDB files with `wfdb.rdsamp`

## License
This project is licensed under the **Attribution Non-Commercial 4.0 International License** - see the [LICENSE](LICENSE) file for details.

Copyright (c) 2025 The General Hospital Corporation

## Acknowledgments
- [WFDB Toolbox](https://github.com/MIT-LCP/wfdb-python)
- [fastparquet](https://github.com/dask/fastparquet)
- [tzlocal](https://github.com/regebro/tzlocal)
- [PhysioNet Header File Information](https://physionet.org/physiotools/wag/header-5.htm)

## Contact
- **Project Maintainer**: Jackie Le  (*jale8[at]mgh[dot]harvard[dot]edu*)
- **Issues**: [WIP]

---
**Last Updated**: August 10, 2025 | **Version**: 1.0.0