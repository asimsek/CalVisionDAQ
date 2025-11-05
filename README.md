# Cal-Vision Crystal Testing: Data Acquisition (DAQ) Tool

**This framework is created for the Cal-Vision Crystal Testing purposes.** <br>
**Only tested with the MacOS with the LAN (ethernet) connection.**


## Install dependencies

```
python3 -m pip install pyvisa pyvisa-py pyusb zeroconf psutil tekdrive --break-system-packages
brew install libusb lsusb git
```


## Set Wi-Fi as the primary internet connection (MacOS)

Change service order in order to not loose internet connection when you connect the oscilloscope via ethernet. 

 1) `System Settings` -> `Network`
 2) Click the `...` (more) button at the bottom/right.
 3) Choose `Set Service Order`
 4) Drag `Wi-Fi` to the top.
 5) Click `OK`.


## Setup GitHub auth credentials

```
git config --global user.name <yourGitHubUserName>
git config --global user.email <yourGitHubEmailAddress>
git config --global http.emptyAuth true
unset SSH_ASKPASS
```

## Pull the CalVision Crystal DAQ testing framework to your local device (MacOS)

```
mkdir CalVision; cd Calvision
git clone --recursive https://github.com/asimsek/CalVisionDAQ
cd CalVisionDAQ
```


## Data Acquisition (DAQ)

> [!TIP]
> Everything you want to change day-to-day (channel, trigger, coincidence, etc.) lives in one file: `siteConfig.py` <br>
> You don’t have to edit the scripts under `utils/`


**List instruments:**

```
python3 main.py --list
```

**The framework allows you to run the script with a `--duration 30` (minutes) or `--unlimited` (requires `ctrl+c` to break/stop the program).**


```
python3 main.py <option: --duration 30 or --unlimited>
```




## Usefull links:


 - [Tektronix Remote Connection](https://www.tek.com/en/documents/technical-brief/working-remotely-with-tek-scopes-tech-brief)
 - [ICICLE Keithley 2410](https://gitlab.cern.ch/icicle/icicle/-/tree/master/icicle)



