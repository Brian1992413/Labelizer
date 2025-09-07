import time
from datetime import datetime, timezone
from airgoutils.constants import Constants
from airgoutils.measure import SniffedData, MeasureBLE, toint, WrongMokoMessageInitialByteError
from airgoutils.communication.mqtt import print_if_debug

DEBUG = False
NAME = 'MOKO'

def parse_gateway(data):
    #http://doc.mokotechnology.com/index.php?s=/page/153
    index = 0
    if toint(data, index, 1) == 0x21:
        index += 1
        device_len = toint(data, index, 1);
        index += 1
        device_id = data[index:index + device_len].decode('utf-8').replace(':', '').upper();
        index += device_len
        quantities = toint(data, index, 1);
        index += 1
        sniffed_data = SniffedData(int(time.time()), mac=device_id)
        if quantities > 0:
            sniffed_data.ble_active = True
            for i in range(quantities):
                first_data_len = toint(data, index, 1);
                index += 1
                name = hex(toint(data, index, 6))[2:].upper();
                index += 6
                rssi = toint(data, index, 1) - 256;
                index += 1
                broadcast_len = toint(data, index, 1);
                index += 1
                broadcast_raw = data[index:index + broadcast_len];

                index += broadcast_len
                measure = MeasureBLE(int(time.time()))
                measure.major = toint(broadcast_raw, 25, 2)
                measure.minor = toint(broadcast_raw, 27, 2)
                measure.mac = name
                measure.rssi = rssi
                measure.name = name

    else:
        raise WrongMokoMessageInitialByteError(data=data)
    return time.time(), device_id, sniffed_data
