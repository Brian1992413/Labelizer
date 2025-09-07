import time
import binascii
import numpy as np
from datetime import datetime, timezone
from airgoutils.constants import Constants
from airgoutils.measure import Bleset, MeasureBLE, get_majmin

import math

DEBUG = False
NAME = 'MINEW'

def complement_a2(N):
    return N if N<128 else N-256

def inverse_complement_a2(n):
    return n if n >0 else n+256

def decode_acceleration(raw):
    if not raw:
        return [None,None,None]
    raw = binascii.unhexlify(raw)
    acc = np.zeros(3)
    for axis, offset in enumerate([0,2,4]):
        acc[axis] = complement_a2(raw[offset])
        acc[axis] += raw[offset+1] / 256

    """
    aux = list(np.round(acc,2))
    if not aux[0] == 0 or not aux[1] == 0 or not aux[2] == 0:
        print("--")
        print(math.atan(aux[1] / math.sqrt(math.pow(aux[0], 2) + math.pow(aux[2], 2))) * 180 / math.pi)
        print(math.atan((-1)*aux[0]/math.sqrt(math.pow(aux[1], 2)+math.pow(aux[2], 2)))*180/math.pi)
        print("--")
    """

    return list(np.round(acc,2))

def ADV_minew(raw):
    #https://docs.google.com/document/d/1-p9nui9-DxZTID6CdUuFBW4q4bTSBIRLtJ_8N4FW3aU/edit?usp=drive_link
    if len(raw) == 52:
        acc_raw = raw[2*14:2*20]
        battery = int(raw[13*2:13*2+2], 16)
        adv_type = Constants.ADV3AXES
    elif len(raw) == 62:
        acc_raw = raw[2*13:2*19]
        battery = None
        adv_type = Constants.ADV6AXES
    elif len(raw) == 46 or len(raw) == 50 or len(raw) == 48:
        acc_raw = None
        battery = int(raw[26:28], 16)
        adv_type = Constants.BATTERY
    else:
        acc_raw = None
        battery = None
        adv_type = Constants.ADV6AXES
    """
    elif len(raw) == 46:
        acc_raw = None
        battery = int(raw[26:28], 16)
        adv_type = Constants.ADVALERT
    """
    return acc_raw, battery, adv_type


class BLEParser:
    def __init__(self, **kwargs):
        self.b_macs_dict = kwargs.get("beacons_dict", {})
        self.bleset = Bleset(self.b_macs_dict.keys())

    @staticmethod
    def parse_gateway(gw):
        MAC, TIME = 'mac', 'timestamp'
        gwaux = gw.pop(0)
        try:
            ts = datetime.strptime(gwaux[TIME], Constants.MINEW_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            ts = datetime.strptime(gwaux[TIME], Constants.MINEWv3_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        if DEBUG:
            print("new message MQTT base", time.ctime(ts), "server", time.ctime(time.time()))
            print(gw)
        mac = gwaux[MAC]
        return ts, mac, gw
    def parse_reading(self, reading):
        # {
        #     "timestamp": "2020-01-14T03:54:09.704Z",
        #     "type": "iBeacon",
        #     "mac": "D4221500000A",
        #     "bleName": "MiniBeacon_00010",
        #     "ibeaconUuid": "FDA50693A4E24FB1AFCFC6EB07647825",
        #     "ibeaconMajor": 10001,
        #     "ibeaconMinor": 19641,
        #     "rssi": -75,
        #     "ibeaconTxPower": -59,
        #     "battery": 28
        # }

        try:
            # Filter by mac, can be done before parsing
            if reading['mac'] not in self.b_macs_dict:
                return None
            # Parses by type
            if reading['type'] == Constants.IBEACON:
                m = self.parse_ibeacon(reading)
            elif reading['type'] == Constants.UNKNOWN:
                m = self.parse_unknown(reading)
            else:
                m = None
                print('Unkown packet')
            # Return the Measure (None if not valid)
            if m:
                m.fill_name(Constants.RETURN_MAC)
            return m
        except Exception as e:
            print('[ERROR] Error while parsing data', reading)
            print(e)
            return None

    def parse_ibeacon(self, reading):

        try:
            reading_ts = datetime.strptime(reading['timestamp'], Constants.MINEW_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            reading_ts = datetime.strptime(reading['timestamp'], Constants.MINEWv3_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        m = MeasureBLE(reading_ts)
        m.mac = reading['mac']
        m.major = reading['ibeaconMajor']
        m.adv_type = Constants.ADVALERT if m.major==Constants.MAJALERT else None
        m.minor = reading['ibeaconMinor']
        m.rssi = reading['rssi']
        m.battery = reading['battery']  # when no battery information, 0 is read
        m.type = Constants.IBEACON

        return m

    def parse_unknown(self, reading):
        try:
            reading_ts = datetime.strptime(reading['timestamp'], Constants.MINEW_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            reading_ts = datetime.strptime(reading['timestamp'], Constants.MINEWv3_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        m = MeasureBLE(reading_ts)
        m.mac = reading['mac']
        m.rssi = reading['rssi']

        raw = reading['rawData']
        m.raw = raw
        if raw[0:14] == Constants.MINEW_ADV_HEADER:
            m.type = Constants.ADV
            m.acc_raw, m.battery, m.adv_type = ADV_minew(raw)
        elif raw[0:16] == Constants.GT_ADV_HEADER:
            m.major, m.minor, m.battery = self.parse_globaltag(raw)
            m.type = Constants.ADV
            # print('GT packet', m.battery)
        elif raw[0:16] == Constants.ACCENT_ADV_HEADER:
            m.major, m.minor, m.battery = self.parse_accent(raw)
            m.type = Constants.ADV
            # print('Accent packet', m.battery)
        elif raw[0:18] == Constants.IR_HEADER:
            m.battery, m.other = self.parse_ir_proximity(raw)
            m.type = Constants.SENSOR
        else:
            # print('Unknown beacon', reading)
            return None

        return m


    @staticmethod
    def parse_accent(raw):
        try:
            parsed_reading = raw.split(Constants.AIRGO_UUID)[-1]
            maj = int(parsed_reading[:4], 16)
            minor = int(parsed_reading[4:8], 16)
            bat = int(parsed_reading[-2:], 16)
            return maj, minor, bat
        except Exception:
            raise Exception(f"Beacon rawdata is not Accent {raw}")

    @staticmethod
    def parse_globaltag(raw):
        def get_gt_battery(bat_level):
            if 100 >= bat_level >= 90:
                battery = 100
            elif 90 > bat_level >= 80:
                battery = 90
            elif 80 > bat_level >= 50:
                battery = 75
            elif 50 > bat_level >= 30:
                battery = 50
            elif 30 > bat_level >= 20:
                battery = 25
            elif 20 > bat_level >= 8:
                battery = 10
            else:
                battery = 6
            return battery

        try:
            parsed_reading = raw.split(Constants.AIRGO_SHORT_UUID)[-1]
            maj_min = bytes.fromhex(parsed_reading).decode("utf-8")
            battery_gt = int(raw[16:18], 16)
            maj = int(maj_min[:2])
            minor = int(maj_min[2:])
            bat = get_gt_battery(battery_gt)
            return maj, minor, bat
        except Exception:
            raise Exception(f"Beacon rawdata is not GlobalTag {raw}")

    @staticmethod
    def parse_iotton(_raw):
        print('Not implemented')
        return None

    @staticmethod
    def parse_minew_info(raw):
        return int(raw[26:28], 16)

    @staticmethod
    def parse_minew(raw):
        return (raw[10:14], int(raw[26:28], 16))

    @staticmethod
    def parse_ir_proximity(raw):
        bat = int(raw[20:22] + raw[18:20], 16) / 100  # Voltage in Volts
        bat = int((bat - 2.7) / 0.4 * 100)  # Assuimng maxV = 3.1 and minV = 2.7
        if raw[22:24] == "20":
            pro = True
        elif raw[22:24] == "00":
            pro = False
        else:
            raise Exception(f"Incorrect format {raw}")
        return bat, pro

