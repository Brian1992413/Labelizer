"""
Definition of Air-Go utility strings
"""


class Constants:

    AIRGO_UUID = '414952474F5F410090499E52B547F14F'
    AIRGO_SHORT_UUID = '414952474F'
    MINEW_TS_FORMAT = '%Y-%m-%dT%H:%M:%SZ'
    MINEWv3_TS_FORMAT = '%Y-%m-%dT%H:%M:%S.%fZ'


    # Minew json constants
    IBEACON = "iBeacon"
    UNKNOWN = "Unknown"
    ADV = "adv(info)"
    ADV3AXES = "3Axes"
    ADV6AXES = "6Axes"
    ADVALERT = "Alert"
    BATTERY = "Battery"
    MAJALERT = 50
    SENSOR = "sensor"  # Manually specified unknown for IR

    # KKM constants
    KKM_SENSOR = 1
    KKM_IBEACON = 4
    KKM_OTHER = 32

    MINEW_ADV_HEADER = "0201060303E1FF"
    GT_ADV_HEADER = "0303BBAA0416BBAA"
    ACCENT_ADV_HEADER = "0201061BFF4C0002"
    IR_HEADER = "02010612FF0D0083BC"

    # REPORTING OPTIONS
    ONLY_IBEACON = 1
    IBEACON_ADV = 2
    ALL = 3

    # MQTT MODES
    NO_FILTER = 0
    FILTER_UUID = 1
    FILTER_UUID_MAJOR = 2
    FILTER_MACS = 3

    RETURN_MAC = 0
    RETURN_MIN = 1
    RETURN_MAJMIN = 2
    RETURN_HEXMAJMIN = 3
