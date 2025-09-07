#! /usr/bin/python

""" A python SQL module for DB management

the DataBase class implements the psycopg2 sql library, providing easier
means of executing queries to set or retrieve information to or from a data
base.

This is version 1.3

In version 1 the module implements the basic fundamental queries:
    select
    insert
    update
    delete

In version 1.2 additional functions are implemented:
    upsert
    multiple_insert

In version 1.3 the module can handle two different database types:
    postgres
    sql server

.. Author: Lluis Queralt Martin
.. Company: Air-Fi
"""

import importlib
from time import sleep
from threading import Thread

POSTGRES = "postgres"
SQLSERVER = "sqlserver"
DB_TYPES = {
    POSTGRES: "psycopg2",
    SQLSERVER: "pyodbc"
}


class DataBase:
    def __init__(self, dbtype, servername, username, password, dbname, schema="public", host=None, port=None, **kwargs):
        """ Function __init__

        establishes a connection to a database according to given initial
        parameters:

        :param dbtype: string type name of database (postgres/sqlserver)
        :param servername: name of the server
        :param dbname: name of the database
        :param schema: main schema where the tables are
        :param host: address (or URL) where the server is located
        :param port: port of the connection
        :param username: user name to access the database
        :param password: password to access the database
        """

        # import library depending on DataBase type
        self.db_type = dbtype
        try:
            self.sql = importlib.import_module(DB_TYPES[dbtype])
        except ImportError:
            raise ValueError(f"Database type {dbtype} not valid")

        # query execution mode
        self.SAFE = 0
        self.FORCE = 1

        self.server_name = servername
        self.db_name = dbname
        self.schema_name = schema + '.'
        self.host = host
        self.port = port
        self.user_name = username
        self.password = password
        self.connection = None
        self.cursor = None

        for key in kwargs:
            print(key, kwargs[key])
        try:
            self.logger = kwargs["logger"]
        except KeyError:
            self.logger = None

        try:
            self.err_log = kwargs["errorlogger"]
        except KeyError:
            self.err_log = None

    def __enter__(self):
        """ Function __enter__

        this function is called automatically when the DataBase is instanced
        inside a with statement.

        :returns: the DataBase instance
        """
        self.open()
        return self

    def __exit__(self, type, value, traceback):
        """ Function __exit__

        this function is called automatically at the end of the with
        statement that instantiated the DataBase.
        """
        self.close()

    def open(self):
        """ Function open

        tries to connect to the database
        """
        url = ""
        if self.logger is not None:
            self.logger.i('Attempting connection on %s at %s ...' % (
                self.db_name, url))
        try:
            if self.db_type == POSTGRES:
                url = self.host + ':' + str(self.port) + '/' + self.server_name
                self.connection = self.sql.connect(hostaddr=self.host,
                                                   port=self.port,
                                                   user=self.user_name,
                                                   password=self.password,
                                                   dbname=self.db_name)
            elif self.db_type == SQLSERVER:
                url = self.server_name
                self.connection = self.sql.connect(f'DSN={self.server_name};'
                                                   f'UID={self.user_name};'
                                                   f'PWD={self.password};'
                                                   f'DATABASE={self.db_name};')
            else:
                raise ValueError(f"Database type {self.db_type} not valid")
            if self.logger is not None:
                self.logger.i('Connected.')
        except self.sql.Error as e:
            if self.logger is not None:
                self.logger.x(e)
            raise ConnectionError('Connection refused')
        except Exception as e:
            if self.logger is not None:
                self.logger.x(e)
            raise ConnectionError('Connection error')

        if self.logger is not None:
            self.logger.i('Attempting connection on %s at %s ...' % (
                self.db_name, url))

    def close(self):
        """ Function close

        closes the current connection of the database.
        """
        self.connection.close()
        if self.logger is not None:
            self.logger.i('Connection closed.')

    @staticmethod
    def parse_fields(fields):
        """ Static function parse_fields

        :param fields: list of strings corresponding to column names of a
        table.
        :returns: string with the proper formatting of the given fields
        for a correct SQL query.
        """
        fields_str = ""
        for field in fields:
            fields_str += '"' + field + '", '
        fields_str = fields_str[:-2]
        return fields_str

    @staticmethod
    def parse_values(values):
        """ Static function parse_values

        :param values: list of values corresponding to column values of a table.
        :return: string with the proper formatting of the given values
        for a correct SQL query.
        """
        values_str = "("
        for value in values:
            if isinstance(value, str) and value != '*':
                value = "'" + value + "'"
            elif isinstance(value, bool):
                value = str(value).lower()
            values_str += str(value) + ", "
        values_str = values_str[:-2] + ")"
        return values_str

    @staticmethod
    def parse_fields_and_values(fields, values):
        """ Static function parse_fields_and_values

        :param fields: list of column names
        :param values: list of values
        :return: string formatted
        """
        fields_values_str = ""
        for column, value in zip(fields, values):
            fields_values_str += column + " = "
            if isinstance(value, str):
                value = "'" + value + "'"
            elif isinstance(value, bool):
                value = str(value).lower()
            fields_values_str += str(value) + ", "
        fields_values_str = fields_values_str[:-2]
        return fields_values_str

    def execute_in_thread(self, query):
        # TODO: replicate behaviour of execute and create thread in other func
        pass

    def execute(self, query, rows=-1):
        """ Function execute

        tries to execute a given query against the database and commits
        changes if succeeded.

        :param query: string to execute against the database
        :param rows: number of rows to be fetched if > 0, all of them otherwise
        """
        # if self.logger is not None:
        #     self.logger.d(query)

        # Wait for any other query to finish
        # if self.cursor is not None:
        #     while not self.cursor.closed:
        #         if self.logger is not None:
        #             self.logger.w("waiting to close cursor")
        #             self.logger.w("Query currently in process %s" %
        #                           self.cursor.query)
        #         sleep(0.5)

        cursor = self.connection.cursor()
        ret_rows = None
        status_message = ""
        try:
            cursor.execute(query)
            try:
                status_message += cursor.statusmessage
            except AttributeError:
                # status_message += "unknown (pyodbc cursor has no status message)"
                pass
            if query.lower().startswith("insert") or query.lower().startswith("update"):
                self.connection.commit()
            status_message += ' Success.'

            if rows >= 0:
                ret_rows = []
                if rows == 0:
                    ret_rows = cursor.fetchall()
                elif rows > 1:
                    ret_rows = cursor.fetchmany(rows)
                else:
                    ret_rows = cursor.fetchone()

        except self.sql.InterfaceError:
            status_message += ' Failed.'
            if self.logger is not None:
                self.logger.x('Error: connection is closed. You must '
                              're-connect to the database')
            else:
                print("connection error")
            self.connection.rollback()
        except self.sql.Error as e:
            status_message += ' Failed.'
            if self.logger is not None:
                self.logger.x("%s\nSQL Error: query failed" % cursor.query)
                self.logger.e("%s\n%s" % (e, e.pgerror))
            else:
                print("query failed", e)
            self.connection.rollback()
        finally:
            # print(status_message)
            # if self.logger is not None:
            #     self.logger.d(status_message)
            cursor.close()
            if ret_rows is not None:
                return ret_rows

    def query(self, query):
        """ Function query

        Directly executes the given query against the database.

        :param query: string to execute against the database
        :return: result of query from database
        """
        if query.lower().startswith('select'):
            return self.execute(query, rows=0)
        return self.execute(query)

    def select(self, table, fields=[], conditions='', order='', rows=0):
        """ Function select

        prepares a SELECT FROM query with the given information and attempts
        to execute it.

        :param table: string name of the table
        :param fields: list of column names to select (defaults to *)
        :param conditions: string formatted with the requirements to execute
        the query
        :param order: string with the required values to order by
        :param rows: number of rows to fetch (defaults to ALL)
        :return: list with tuples containing the values of the columns in
        the specified fields
        """
        if not fields:
            fields_select = '*'
        else:
            fields_select = self.parse_fields(fields)
        query = 'SELECT ' + fields_select
        query += ' FROM ' + self.schema_name + '"' + table + '"'
        if conditions != '':
            query += ' WHERE ' + conditions
        if order != '':
            query += ' ORDER  BY ' + order

        select_rows = self.execute(query, rows=rows)

        if type(fields) is list and len(fields) == 1:
            select_rows = [elem[0] for elem in select_rows]
        return select_rows

    def insert(self, table, fields=[], values=[]):
        """ Function insert

        prepares an INSERT INTO query with the given information and attempts
        to execute it.

        :param table: string name of the table
        :param fields: list of column names to insert values
        :param values: list of the values to insert in the column corresponding
        to the same index of the fields list
        """

        if type(values[0]) == tuple or type(values[0]) == list:
            parsed_values = self.parse_multiple_values(values)
        else:
            parsed_values = self.parse_values(values)

        if fields is [] or values is []:
            print('Error: No fields or values specified')
            return
        query = 'INSERT INTO ' + self.schema_name + '"' + table + '" '
        query += "(" + self.parse_fields(fields) + ")"
        query += ' VALUES ' + parsed_values

        self.execute(query)

    def update(self, table, fields=[], values=[], conditions='', mode=0):
        """ Function update

        prepares an UPDATE TABLE query with the given information and
        attempts to execute it.

        :param table: string name of the table
        :param fields: list column names to update their values
        :param values: list of values to update each corresponding column
        :param conditions: string formatted with the requirements to execute
        the query
        :param mode: int indicating in which mode (SAFE or FORCE) should the
        query be executed (defaults to SAFE)
        Only use FORCE if conditions is empty
        """
        if fields is [] or values is []:
            print('Error: No new values for fields specified')
            return
        query = 'UPDATE ' + self.schema_name + '"' + table + '" '
        query += ' SET ' + self.parse_fields_and_values(fields, values)
        if conditions != '':
            query += ' WHERE ' + conditions
        else:
            print('WARNING: Updating values without WHERE condition!')
            if mode != self.FORCE:
                print('prevented UPDATE from harming the database')
                return

        self.execute(query)

    def upsert(self, table, fields=[], values=[], conflict=''):
        """ Function upsert

        prepares an UPSERT query with the given information and attempts
        to execute it.

        :param table: string name of the table
        :param fields: list of column names to insert values
        :param values: list of the values to insert in the column corresponding
        :param conflict: for the update
        """
        if fields is [] or values is []:
            print('Error: No fields or values specified')
            return

        if type(values[0]) == tuple or type(values[0]) == list:
            parsed_values = self.parse_multiple_values(values)
        else:
            parsed_values = self.parse_values(values)

        query = 'INSERT INTO ' + self.schema_name + '"' + table + '" '
        query += "(" + self.parse_fields(fields) + ")"
        query += ' VALUES ' + parsed_values
        query += ' ON CONFLICT ' + '(' + conflict + ') DO UPDATE SET '
        query += self.parse_fields_on_conflict(fields)
        query += ';'

        print(query)

        self.execute(query)

    def multiple_insert(self, table, fields=[], values=[]):
        """ Function insert

        prepares an INSERT INTO query with the given information and attemps
        to execute it.

        :param table: string name of the table
        :param fields: list of column names to insert values
        :param values: list of the values to insert in the column corresponding
        to the same index of the fields list
        """

        if fields is [] or values is []:
            print('Error: No fields or values specified')
            return

        if type(values[0]) == tuple:
            parsed_values = self.parse_multiple_values(values)
        else:
            parsed_values = self.parse_values(values)

        query = 'INSERT INTO ' + self.schema_name + '"' + table + '" '
        query += "(" + self.parse_fields(fields) + ")"
        query += ' VALUES ' + parsed_values
        query += ';'

        print(query)

        self.execute(query)

    @staticmethod
    def parse_fields_on_conflict(fields):
        print(fields)
        excluded_fields = ''
        for f in fields:
            excluded_fields += f + ' = excluded.' + f + ', '

        return excluded_fields.strip(', ')

    @staticmethod
    def parse_multiple_values(tuple_values):
        tuple_values_str = ''
        for values in tuple_values:
            values_str = "("
            for value in values:
                if isinstance(value, str) and value != '*':
                    value = "'" + value + "'"
                values_str += str(value) + ", "
            values_str = values_str[:-2] + ")"
            tuple_values_str += values_str + ', '
        return tuple_values_str.strip(', ')

    def delete(self, table, conditions='', mode=0):
        """ Function delete

        prepares a DELETE FROM query with the given information and
        attempts to execute it.

        :param table: string name of the table
        :param conditions: string formatted with the requirements to execute
        the query
        :param mode: int indicating in which mode (SAFE or FORCE) should the
        query be executed (defaults to SAFE)
            Only use FORCE if conditions is empty
        """
        query = 'DELETE FROM ' + self.schema_name + '"' + table + '" '
        if conditions != '':
            query += ' WHERE ' + conditions
        else:
            print('WARNING: Deleting without WHERE condition!')
            if mode != self.FORCE:
                print('prevented DELETE from harming the database')
                return

        self.execute(query)


# main function
# ONLY FOR TESTING PURPOSES
def main():
    server_name = "Server_tram"
    db_name = "TramDB"
    schema_name = "public"
    host = "79.137.44.122"
    port = 5432
    user_name = "postgres"
    password = "AIRFI2014"

    with DataBase(server_name, db_name, schema_name, host, port, user_name, password) as db:
        # db.connect()
        # db.close()
        last_line = db.select('Line', order='id DESC', rows=1)
        print(last_line)
        if not last_line:
            last_line = 0
        else:
            last_line = last_line[0]
        db.delete('Line', mode=db.FORCE)
        num_lines = 4
        for i in range(last_line, last_line + num_lines):
            db.insert('Line', fields=['name'], values=['linea T' + str(i)])
        db.update('Line', fields=['name'], values=['tram baix'],
                  conditions="name='linea T0'")
        lines = db.select('Line', conditions="name='tram baix'",
                          order='id DESC')
        print(lines)


if __name__ == "__main__":
    main()
