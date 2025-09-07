import configparser
# from database.dbmanager import DataBase
from .passwords import CryptoPassword

# PASSWORD_KEYWORDS = ['password', 'Password', 'passwd', 'pass']
PASSWORD_KEYWORDS = []


class Config(object):
    """
    Config class
    This object contains all the configuration parameters needed for any of the Air-Go Locator modules or even your own

    The attributes of the Config class are the different groups (sections) of configurations that you want to have,
    and those Sections contain all the configuration parameters.

    When you create a Config from a file or DB you can access any parameter as:
    cfg = Config()
    [...]  # read config from file/DB
    cfg.<section>.<parameter>

    You can create a Config from reading a configuration file (.ini) or from one or more tables of a DataBase,
    in which case you must provide the list of individual queries denoting how to get each parameter
    """
    def __init__(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs
        self.path = '.'
        pass

    def __repr__(self):
        return str(self.__dict__)

    def read_file(self, file_name):
        config = configparser.RawConfigParser()
        config.read(file_name, encoding="utf-8")
        path_index = file_name.rfind('/')
        if path_index > 0:
            self.path = file_name[:path_index]
        for section in config.sections():
            self.__setattr__(section.lower(), Section(config.items(section), *self._args, **self._kwargs))
        return self

    def get(self, section, name, default):
        try:
            return self.__getattribute__(section).__getattribute__(name)
        except AttributeError:
            return default

    # def read_database(self, db_connection, queries):
    #     assert isinstance(db_connection, DataBase)
    #     with db_connection as db:
    #         for query in queries:
    #             attr = query[query.lower().find("select ") + 7 : query.lower().find(" from")]

    ## TODO: re-think and fix
    #             for at in fields.split(','):
    #                 self.__setattr__(attr, db.query(query))


class Section(object):
    """
    Class Section
    represents all the configuration parameters of an specific group (or subsection) of a configuration

    """

    def __init__(self, items, *args, **kwargs):
        for attr, val in items:
            if kwargs.get("parse_passwords", False):
                if attr in PASSWORD_KEYWORDS:
                    cp = CryptoPassword()
                    val = '"' + cp.get_decrypted_password(val) + '"'
            self.__setattr__(attr.lower(), eval(val))

    def __repr__(self):
        return str(self.__dict__)
