import json
import copy
import pandas as pd

UNIT_METERS = 'm'
UNIT_PIXELS = 'px'
UNIT_GLOBAL = 'GPS'

class LocationPredictions():
    def __init__(self, tags=None, data=None):
        self.cols = ['TAG', 'area', 'p']
        self.tags = set(tags)
        self.df = pd.DataFrame(data, columns=self.cols)

    def append(self, data):
        self.df = pd.concat([self.df, pd.DataFrame(data)])

    def not_seen(self):
        return list(self.tags.difference(set(self.df.TAG.unique())))
    def len(self):
        return len(self.df)
    def serialize(self):
        return self.df.to_json(orient='index')
    def unserialize(self, jsonstring):
        self.df = pd.read_json(jsonstring, orient='index')
        return self

    def iter(self):
        """
        Use:
        def update_location(request): en views.py (air-go-healthcare-system)

        for row in self.iter():
            print(row)
        """
        for i, row in self.df.iterrows():
            yield row.tolist()

class Prediction(object):
    """
    Prediction class

    Base object to send predicted locations in JSON format.
    """

    def __init__(self, ts, locations=None, **kwargs):
        assert isinstance(locations, list) and all([isinstance(_, Location) for _ in locations])
        self.ts = int(ts)
        self._locations = locations if locations is not None else []
        self.locations_key = kwargs.get("loc_key", "locations")
        assert isinstance(self.locations_key, str)

    def add_location(self, location):
        assert isinstance(location, Location)
        self._locations.append(location)

    def get_locations(self):
        return copy.copy(self._locations)

    def to_json(self):
        d = {
            "ts": self.ts,
            self.locations_key: [loc.to_json() for loc in self._locations]
        }
        return json.dumps(d)

    def as_dict(self):
        d = {
            "ts": self.ts,
            self.locations_key: [loc.as_dict() for loc in self._locations]
        }
        return d

    def __repr__(self):
        return str(self.__dict__)


class Location(object):
    def __init__(self, **kwargs):
        for kwarg in kwargs:
            self.set_field(kwarg, kwargs[kwarg])
        pass

    @staticmethod
    def get_tag_hex(major, minor):
        """
        :param major: (string) major of beacon
        :param minor: (string) minor of beacon
        :return: hexadecimal representation of tag_mac = 0x(major+minor)
        """
        assert isinstance(major, str) and isinstance(minor, str)
        return hex((int(major, 16) << 16) + int(minor, 16))

    def set_field(self, name, value):
        self.__setattr__(name, value)

    def to_json(self):
        return json.dumps(self.__dict__)

    def as_dict(self):
        return copy.copy(self.__dict__)

    def __repr__(self):
        return str(self.__dict__)


class PositionLocation(Location):
    def __init__(self, ts, mac, major, minor, poslocal, units, posglobal, map):
        super(PositionLocation, self).__init__(ts=ts)
        self.mac = mac
        self.tag = self.get_tag_hex(major, minor)
        self.major = major
        self.minor = minor
        self.x = poslocal[0]
        self.y = poslocal[1]
        self.units = units
        self.lat = posglobal[0]
        self.lon = posglobal[1]
        self.mapID = map


class AreaLocation(Location):
    def __init__(self, ts, major, minor, area, count):
        super(AreaLocation, self).__init__(ts=ts)
        self.tag = self.get_tag_hex(major, minor)
        self.major = major
        self.minor = minor
        self.area = area
        self.count = int(count)


if __name__ == '__main__':
    from time import time
    lp = LocationPredictions(tags=None, data=[[1,2,3],[4,5,6]])
    for row in lp.iter():
        print(row)
    al = AreaLocation(time(), '0024', '0001', 68, 5)
    pl = PositionLocation(time(), 'A:B:C:D', '0027', '00a1', (0, 0), UNIT_METERS, (14.2342, 2.1413), 'p0')
    print(al.tag)
    j = pl.to_json()
    print(j, type(j))
    import time

    p = Prediction(time.time(), [al, pl, Location()])
    # p.add_location(al)
    # p.add_location(pl)
    print(p, type(p))
    print(p.to_json(), type(p.to_json()))
    print(p.as_dict(), type(p.as_dict()))
    print(type(p.get_locations()))
    for l in p.get_locations():
        print(type(l.as_dict()))

    print("custom location")
    print(Location(name="lluis", mode="test", id=0).to_json())
    pass
