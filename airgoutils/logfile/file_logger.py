import logging
from logging.handlers import TimedRotatingFileHandler
import os
import sys
import time

LOG_FORMAT = "%(asctime)s - [%(levelname)s]: %(message)s"
LOG_EXT = ".log"
ERR_EXT = ".err"
TIME_FORMAT = "%Y-%m-%d_%H-%M-%S"


def get_log_file_name(file_name):
    """
    Auxiliar function to get the file name of the logfile
    :param file_name: path to desired log file (can contain '/')
    :return: path to the log file formatted with the current time stamp (format: <file_name>_TIMESTAMP>)
    """
    # check if the file name contains directories
    dir_index = file_name.rfind('/')
    if dir_index > 0:
        # if there are directories which don't exist, create them
        directory = file_name[: dir_index]
        if not os.path.exists(directory):
            os.makedirs(directory)

    # check if the file name has an extension included
    # ext_index = file_name.lower().find(extension)
    # if ext_index > 0:
    #     f_name = file_name.lower().split(extension)[0]
    #     ext = file_name[ext_index:]
    #     return f_name + "_" + time.strftime(TIME_FORMAT) + ext

    return file_name + "_" + time.strftime(TIME_FORMAT)


class Logger(object):
    """
    Logger class

    Uses the python logging module and implements its own handlers.
    Creates two files for a given file name (.log and .err) and adds the current time stamp to the file name.
    """
    def __init__(self, file_name, when='D', interval=1, capture_stdout=False, capture_stderr=False, logger_name='',
                 log_debug=False):
        level = logging.DEBUG if log_debug else logging.INFO
        formatter = logging.Formatter(LOG_FORMAT)
        self.file = get_log_file_name(file_name)

        self.handler = TimedRotatingFileHandler(self.file + LOG_EXT, when=when, interval=interval)
        self.handler.setLevel(level)
        self.handler.setFormatter(formatter)

        self.err_handler = logging.FileHandler(self.file + ERR_EXT, mode='a')
        self.err_handler.setLevel(logging.ERROR)
        self.err_handler.setFormatter(formatter)

        self.logger = logging.getLogger("Air-Fi Logger "+logger_name)
        self.logger.setLevel(logging.DEBUG)

        self.logger.addHandler(self.handler)
        self.logger.addHandler(self.err_handler)

        self.write_log_header("Execution on " + time.ctime() + ": Log created")
        self.write_error_header("Execution on " + time.ctime() + ": Error log created")
        if capture_stdout:
            sys.stdout = open(self.file + LOG_EXT, 'a')
        if capture_stderr:
            sys.stderr = open(self.file + ERR_EXT, 'a')

    @staticmethod
    def write_header(file, header):
        with open(file, 'w') as f:
            f.write(("-" * len(header)) + "\n")
            f.write(header + "\n")
            f.write(("-" * len(header)) + "\n")

    def write_log_header(self, header):
        self.write_header(self.file + LOG_EXT, header)

    def write_error_header(self, header):
        self.write_header(self.file + ERR_EXT, header)

    def log(self, message, level=logging.DEBUG):
        self.logger.log(level=level, msg=message)

    def d(self, message, *args, **kwargs):
        self.logger.debug(message, *args, **kwargs)

    def i(self, message, *args, **kwargs):
        self.logger.info(message, *args, **kwargs)

    def w(self, message, *args, **kwargs):
        self.logger.warning(message, *args, **kwargs)

    def e(self, message, *args, **kwargs):
        self.logger.error(message, *args, **kwargs)

    def c(self, message, *args, **kwargs):
        self.logger.critical(message, *args, **kwargs)

    def x(self, message, *args, **kwargs):
        self.logger.exception(message, *args, **kwargs)


class PseudoLogger(object):
    """
    PseudoLogger class.

    Imitates Logger class. Does absolutely nothing.
    Useful when you want a useless class that looks like logger.
    Useful for pretending to log, but not for logging.
    """
    def __init__(self, *args, **kwargs):
        pass

    @staticmethod
    def write_header(*args, **kwargs):
        pass

    def write_log_header(self, *args, **kwargs):
        pass

    def write_error_header(self, *args, **kwargs):
        pass

    def log(self, *args, **kwargs):
        pass

    def d(self, *args, **kwargs):
        pass

    def i(self, *args, **kwargs):
        pass

    def w(self, *args, **kwargs):
        pass

    def e(self, *args, **kwargs):
        pass

    def c(self, *args, **kwargs):
        pass

    def x(self, *args, **kwargs):
        pass

