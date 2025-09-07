import time
from datetime import datetime, timezone
from airgoutils.constants import Constants
from airgoutils.measure import SniffedData, Bleset, MeasureBLE, get_majmin
from airgoutils.communication.gwvendors.minew import ADV_minew
from airgoutils.communication.mqtt import print_if_debug

DEBUG = False
NAME = 'KKM'

def parse_gateway(gw):
    # {
    #     "msg": "advData", "obj": [
    #     {
    #         "dmac": "51DC0EA4AE30", "refpower": -75, "uuid": "FB349B5F80000080001000003CFE0000",
    #         "majorID": "4115",
    #         "rssi": -80, "minorID": "077F", "type": 4, "time": "2019-09-02 09:47:42"},
    #      {
    #         "dmac": "231824EA7DE0", "refpower": -59, "uuid": "7777772E6B6B6D636E2E636F6D000001",
    #         "majorID": "0001",
    #         "rssi": -64, "minorID": "0001", "type": 4, "time": "2019-09-02 09:47:43"}
    #          ],
    # "gmac": "D03304002122"}
    MAC, TIME = 'gmac', 'time'
    try:
        ts = datetime.strptime(gw[TIME], Constants.MINEW_TS_FORMAT).replace(
            tzinfo=timezone.utc).timestamp()
    except ValueError:
        ts = datetime.strptime(gw[TIME], Constants.MINEWv3_TS_FORMAT).replace(
            tzinfo=timezone.utc).timestamp()
    if DEBUG:
        print("new message MQTT base", time.ctime(ts), "server", time.ctime(time.time()))
        print(gw)
    mac = gw[MAC]
    return ts, mac, gw['obj']


class BLEParser:
    def __init__(self, **kwargs):
        self.uuid_filter = kwargs.get("filter_uuid", False)
        self.major_filter = kwargs.get("filter_major", False)
        self.b_mac_filter = kwargs.get("filter_mac_tag", False)
        self.b_macs_dict = kwargs.get("b_macs_dict", {})
        self.majors = kwargs.get("majors", [])
        self.force_majmin_from_mac = kwargs.get("force_major_from_mac", False)
        self.force_min_from_mac = kwargs.get("force_min_from_mac", False)
        self.return_mode = kwargs.get("return_mode", Constants.RETURN_MAC)
        self.bleset = Bleset(self.b_macs_dict.keys())

    def parse_reading(self, reading):


        # {
        #     "msg": "advData", "obj": [
        #     {
        #         "dmac": "0A2024EA7DE0", "advCnt": 13586020, "vbatt": 3050, "secCnt": 13655980, "temp": 33,
        #         "time": "2019-09-02 09:51:11", "rssi": -63, "type": 8
        #     },
        #     {
        #         "dmac": "7996010A33DD", "advCnt": 13848450, "vbatt": 3113, "secCnt": 13917330, "temp": 26,
        #         "time": "2019-09-02 09:51:12", "rssi": -75, "type": 8
        #     }
        # ], "gmac": "D03304002122"}

        try:
            # Filter by mac, can be done before parsing
            if self.b_mac_filter and reading['gmac'] not in self.b_macs_dict:
                return None
            # Parses by type
            if reading['type'] == Constants.KKM_IBEACON:
                m = self.parse_ibeacon(reading)
            elif reading['type'] == Constants.KKM_OTHER:
                m = self.parse_unknown(reading)
            else:
                m = None
                print('Unkown packet')
            # Return the Measure (None if not valid)
            if m:
                m.fill_name(self.return_mode)
            return m
        except Exception as e:
            print('[ERROR] Error while parsing data', reading)
            print(e)
            return None

    def parse_ibeacon(self, reading):
        if self.uuid_filter and reading['uuid'] != Constants.AIRGO_UUID:
            return None
        if self.major_filter and reading['majorID'] not in self.majors:
            return None

        try:
            reading_ts = datetime.strptime(reading['time'], Constants.MINEW_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            reading_ts = datetime.strptime(reading['time'], Constants.MINEWv3_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        m = MeasureBLE(reading_ts)
        m.mac = reading['dmac']
        m.major = reading['majorID']
        m.minor = reading['minorID']
        m.rssi = reading['rssi']
        m.battery = reading['battery']  # when no battery information, 0 is read
        m.type = Constants.IBEACON

        if self.force_majmin_from_mac and get_majmin(m.major, m.minor) != self.b_macs_dict[m.mac]:
            print('MAC and major minor do not correspond')
        if self.force_min_from_mac and m.minor != self.b_macs_dict[m.mac]:
            print('MAC and minor do not correspond')
        return m

    def parse_unknown(self, reading):
        # {
        #     "msg": "advData", "obj": [
        #     {
        #         "dmac": "0A2024EA7DE0", "advCnt": 13586020, "vbatt": 3050, "secCnt": 13655980, "temp": 33,
        #         "time": "2019-09-02 09:51:11", "rssi": -63, "type": 8
        #     },
        #     {
        #         "dmac": "7996010A33DD", "advCnt": 13848450, "vbatt": 3113, "secCnt": 13917330, "temp": 26,
        #         "time": "2019-09-02 09:51:12", "rssi": -75, "type": 8
        #     }
        # ], "gmac": "D03304002122"}
        try:
            reading_ts = datetime.strptime(reading['time'], Constants.MINEW_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        except ValueError:
            reading_ts = datetime.strptime(reading['time'], Constants.MINEWv3_TS_FORMAT).replace(
                tzinfo=timezone.utc).timestamp()
        m = MeasureBLE(reading_ts)
        m.mac = reading['dmac']
        m.rssi = reading['rssi']

        raw = reading['data1']
        m.raw = raw
        if raw[0:14] == Constants.MINEW_ADV_HEADER:
            m.type = Constants.ADV
            m.acc_raw, m.battery, m.adv_type = ADV_minew(raw)

        if self.force_majmin_from_mac:
            m.major = self.b_macs_dict.get(m.mac) // 10000
            m.minor = self.b_macs_dict.get(m.mac) % 10000
        elif self.force_min_from_mac:
            m.major = 0
            m.minor = self.b_macs_dict.get(m.mac)
        return m
