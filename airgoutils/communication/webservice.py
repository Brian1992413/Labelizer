#!/usr/bin/python
"""

"""

from .dispatch import DataSender, DataReceiver, Serializer
from werkzeug.serving import run_simple
from werkzeug.wrappers import Request, Response
import requests
import cherrypy
from time import time, ctime

DEBUG = False
GET_REQUEST = 'GET'
POST_REQUEST = 'POST'

if not DEBUG:
    cherrypy.config.update({'log.screen': False})

class WSCallback(object):

    def __init__(self, request_queue):
        self.queue = request_queue

    def wsgi_app(self, environ, start_response):
        request = Request(environ)
        response = self.dispatch_request(request)
        return response(environ, start_response)

    def dispatch_request(self, request):
        if request.method == POST_REQUEST:
            j = request.get_data(as_text=True)
            self.queue.put(j)
            return Response('')

    def __call__(self, environ, start_response):
        return self.wsgi_app(environ, start_response)


class WebService(object):
    def __init__(self, request_queue, ip='127.0.0.1', port=5000, *args):
        # open connection to Web Service
        self.queue = request_queue
        self.app = WSCallback(self.queue)
        self.ip = ip
        self.port = port

    def start(self, *args):
        run_simple(self.ip,
                   self.port,
                   self.app,
                   use_debugger=False,
                   use_reloader=False,
                   processes=1)


# TODO: class SocketCommunication

@cherrypy.expose
class AirGoREST(object):
    """
    Base class for providing a RESTful interface to a resource.

    To use this class, simply derive a class from it and implement the methods you want to support.
    The list of possible methods are:
    handle_GET
    handle_PUT
    handle_POST
    handle_DELETE
    """

    @cherrypy.expose
    def default(self, *vpath, **params):
        # Check all possible methods
        method = getattr(self, "handle_" + cherrypy.request.method, None)
        if not method:
            methods = [x.replace("handle_", "") for x in dir(self) if x.startswith("handle_")]
            cherrypy.response.headers["Allow"] = ",".join(methods)
            raise cherrypy.HTTPError(405, "Method not implemented.")
        return method(*vpath, **params)


class AirGoWebServer(object):
    """
    Base class for defining a web server. To implement any routes for the URL simply set a keyword argument
    (with the name of the path) and provide the corresponding AirGoREST handler.
    """

    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            if isinstance(v, AirGoREST):
                self.__setattr__(k, v)

    @cherrypy.expose
    def index(self):
        """
        This is the URL starting at /
        Simply overwrite this method if you want a different message.
        :return: the content of GET response
        """
        return "Air-Go REST example."


class AirGoWebApp(object):
    def __init__(self, ip='127.0.0.1', port=8080, app=None, **kwargs):
        self.app = app if app is not None else AirGoWebServer(**kwargs)
        self.ip = ip
        self.port = port

        # self.rest_conf = {
        #     '/': {
        #         'request.dispatch': cherrypy.dispatch.MethodDispatcher(),
        #         # 'tools.sessions.on': True,
        #         # 'tools.response_headers.on': True,
        #         # 'tools.response_headers.headers': [('Content-Type', 'text/plain')],
        #     }
        # }
        cherrypy.config.update({'server.socket_host': ip,
                                'server.socket_port': port})

    def start(self):
        # mount connection to custom Web Server
        cherrypy.quickstart(self.app)


class ReceiverWS(DataReceiver):
    def __init__(self, host, port):
        super(ReceiverWS, self).__init__(host, port)
        self.url = "http://" + self.host + ':' + str(self.port) + '/'
        self.serializer = Serializer()
    def _receive_data(self, url):
        print("GET request on", self.url + url)
        try:
            result = requests.get(self.url + url)
            print(result.status_code)
            if result.ok:
                self.result = result.json()
            else:
                print(f"Error ({result.status_code}): {result.reason}")
                self.result = None
        except Exception as e:
            print(e)
            self.result = None


class SenderWS(DataSender):
    def __init__(self, host, port, **kwargs):
        super(SenderWS, self).__init__(host, port, **kwargs)
        self.url = "http://" + self.host + ':' + str(self.port) + '/'
        self.serializer = Serializer()
        pass

    def _send_data(self, message, url):
        if DEBUG:
            print(type(message), message, url)
            print("POST on", self.url + url, message)
        try:
            response = requests.post(self.url + url, data=self.serializer.serialize(message))
            self.sent = response.ok
            if DEBUG:
                print(response.status_code)
                print(response.content)
            if not response.ok:
                print(f"[{ctime(time())}] Error ({response.status_code}): {response.reason}")
                if self.log:
                    self.log.e(f"({response.status_code}): {response.reason}")
            elif DEBUG:
                print("success POSTing")
        except Exception as e:
            print(e)
            if self.log:
                self.log.x(e)
        pass
