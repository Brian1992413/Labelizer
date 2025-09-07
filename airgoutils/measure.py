"""

"""
import json
import copy

# from keras.api._v2.keras import backend as K
# from keras import backend as K

from airgoutils.constants import Constants
from datetime import datetime, timezone
import binascii
import pandas as pd
import numpy as np
import os.path as ospath
import os,time, pickle
import tensorflow as tf
from tensorflow.keras import backend as K
from tensorflow.keras.models import load_model
from tensorflow.keras.layers import Layer, Concatenate, Reshape
from tensorflow.keras.utils import custom_object_scope
from multiprocessing import Pool
# from scipy.fftpack import dct


class Imu_Data():
    def __init__(self, scale, features):
        self.features = features #['module', 'jerk']
        self.scale = scale
    def add_features(self,x):
        shape = list(x.shape)
        ret =[]
        if 'acc' in self.features:
            ret.append(x)
        if 'jerk' in self.features:
            jerk = np.zeros(x.shape)
            jerk[:,1:,:] = x[:,:-1,:] - x[:,1:,:]
            ret.append(jerk)
        if 'jerk_mod' in self.features:
            jerk = np.zeros(x.shape)
            jerk[:, 1:, :] = x[:, :-1, :] - x[:, 1:, :]
            jerk_mod = np.sqrt((jerk ** 2).sum(axis=-1)).reshape(jerk.shape[:2]+(-1,))
            print('VALOR MAXIMO JERK_MOD ----> {}'.format(np.max(np.array(jerk_mod))))
            ret.append(jerk_mod)
        if 'module' in self.features:
            shape[2] = 1
            module = np.sqrt((x ** 2).sum(axis=-1)).reshape(shape)
            print('VALOR MAXIMO ACC_MOD ----> {}'.format(np.max(np.array(module))))
            ret.append(module)
        ret = np.concatenate(ret,axis=-1)
        if self.scale:
            return ret/self.scale
        else:
            return ret

toint = lambda data, o, l: int.from_bytes(data[o:o + l], byteorder='big', signed=False)

def get_majmin(maj, min):
    return maj * 10000 + min


class WrongMessageError(Exception):
    """Base exception for parsers and decoding messages"""

    def __init(self, message="Message decoding error"):
        self.message = message
        super().__init__(self.message)

class WrongMokoMessageInitialByteError(WrongMessageError):
    """Risen when attempting to decode a message from a Moko Base that does not start with the byte
    0x21"""

    def __init__(self, data, message="Message does not start with byte 0x21"):
        self.data = data
        self.message = message
        super().__init__(self.message)

    def __repr__(self):
        return f"{self.data} -> {self.message}"

    def __str__(self):
        return f"{self.data} -> {self.message}"

class SniffedData(object):
    """
    SniffedData class
    This class represents a container object to store measures received from devices.

    Attributes:
         ts: time stamp of the message
         base: mac address of sending device
         _measures: list of device measures
    """

    def __init__(self, ts, mac, measures=None):
        if measures is not None:
            assert isinstance(measures, list) and all([isinstance(_, Measure) for _ in measures])
        self.ts = int(ts)
        self.base = mac
        self.ble_active = False
        self._measures = measures if measures is not None else []

    def add_measure(self, measure):
        assert isinstance(measure, Measure)
        self._measures.append(measure)

    def get_measures(self):
        return copy.copy(self._measures)

    def num_measures(self):
        return len(self._measures)

    def to_json(self):
        d = {
            "ts": self.ts,
            "base": self.base,
            "measures": [m.as_dict() for m in self._measures]
        }
        return json.dumps(d)

    def as_dict(self):
        return copy.copy(self.__dict__)

    def __repr__(self):
        return str(self.__dict__)


class Measure(object):
    def __init__(self):
        pass

    @staticmethod
    def get_tag_hex(major, minor):
        """
        :param major: (string) major of beacon
        :param minor: (string) minor of beacon
        :return: hexadecimal representation of tag_mac = 0x(major+minor)
        """
        return hex((int(major, 16) << 16) + int(minor, 16))

    def as_dict(self):
        return copy.copy(self.__dict__)

    def to_json(self):
        return json.dumps(self.__dict__)

    def __repr__(self):
        return str(self.__dict__)


class MeasureBLE(Measure):
    """
    MeasureBLE class
    This represents a reading of a bluetooth device (beacon or tag).
    """

    def __init__(self, ts):
        super(MeasureBLE, self).__init__()
        self.ts = ts #int(ts)
        self.mac = ''
        self.major = ''
        self.minor = ''
        self.rssi = 0
        self.battery = -1
        self.type = ''
        self.name = ''
        self.adv_type = None
        self.acc_raw = None #'0019000700FA'
        pass

    def fill_name(self, how):
        if how == Constants.RETURN_MAC:
            self.name = self.mac
        elif how == Constants.RETURN_MIN:
            self.name = self.minor
        elif how == Constants.RETURN_MAJMIN:
            self.name = get_majmin(self.major, self.minor)
        elif how == Constants.RETURN_HEXMAJMIN:
            self.name = '0x' + '{:02x}'.format(self.major) + '{:04x}'.format(self.minor)
    def to_dict(self):
        return {'ts': self.ts, 'mac':self.mac, 'rs':self.rssi, 'bat':self.battery, 'type':self.type,'adv_type': self.adv_type}

class MeasureWiFi(Measure):
    """
    MeasureWifi class
    This represents a reading of a device with Wi-Fi enabled (smartphone or AP)
    """

    def __init__(self):
        super(MeasureWiFi, self).__init__()
        self.associated = False
        pass

    @staticmethod
    def parse_xirrus(raw):
        pass


class Bleset():
    # recibe una lista de macs
    # crea un set de diferentes OUI (identificador de fabricante
    # metodo isin primero descarta fabricantes no incluidos en la lista corta
    # luego acepta los que estan incluidos
    # devuelve True si la mac esta incluida sino False
    # pensada inicialmente para MokoDecoder
    def __init__(self, blelist):
        self.bleset = set(blelist)
        self.oui_set = set([ble[:6] for ble in blelist])

    def isin(self, mac):
        if mac[:6] not in self.oui_set:
            return False
        else:
            return mac in self.bleset


def kalman(df, alpha=.05):
    yn = df.copy()
    yn.iloc[0] = df.iloc[0]
    for i in range(1,len(yn)):
        yn.iloc[i] = yn.iloc[i-1]*(1-alpha) + df.iloc[i] * alpha
    return yn


class DCTLayer(Layer):
    def __init__(self, type=2, norm='ortho', **kwargs):
        super(DCTLayer, self).__init__(**kwargs)
        self.type = type
        self.norm = norm
        self.concat_layer = Concatenate()

    def build(self, input_shape):
        super(DCTLayer, self).build(input_shape)

    def call(self, x):
        # Transponer el tensor para que la operación dct se realice en el último eje
        x_transposed = tf.transpose(x, perm=[0, 2, 1])
        # Aplicar la DCT
        dct_result = tf.signal.dct(x_transposed, type=self.type, norm=self.norm)
        # Transponer nuevamente para volver al formato original
        dct_result = tf.transpose(dct_result, perm=[0, 2, 1])
        # Calculate L2 norm along axis=-1
        # norm_result = tf.norm(x, axis=-1, keepdims=True)
        # Concatenar la DCT con la entrada original
        # concatenated_result = self.concat_layer([x, dct_result, norm_result])
        concatenated_result = self.concat_layer([x, dct_result])
        return concatenated_result

    def compute_output_shape(self, input_shape):
        # La forma de salida será el doble de la forma de entrada
        return (input_shape[0], input_shape[1], input_shape[2] * 2)


class Resample():
    def __init__(self, batch_size, period = '106ms'): # '106L'):
        self.batch_size=batch_size
        self.period = period
    def resample(self, df):
        return df.resample(self.period).mean(numeric_only=True).interpolate()


module = lambda x: (x**2).sum(axis=-1)**.5


def add_module(x):
    return np.concatenate([x, module(x).reshape(*x.shape[:-1], 1)], axis=-1)


def find_lapses(imu, resample, interpolate=True):
    # imu
    #                                 TS    ax    ay    az
    # 4616 2023-11-07 14:33:06.506000042  0.08  0.78  0.63
    # 4617 2023-11-07 14:33:07.184000015  0.08  0.78  0.63
    # 4618 2023-11-07 14:33:07.361000061  0.08  0.78  0.63
    """
    Encuentra lapsos en los datos del IMU y los segmenta, resampleando si es necesario.

    Parameters:
    imu (pd.DataFrame): DataFrame con las columnas ['TS', 'ax', 'ay', 'az']
    resample (function): Función para resamplear los datos.
    interpolate (bool): Indica si se deben interpolar los datos (default: True)

    Returns:
    list: Lista de DataFrames segmentados y opcionalmente interpolados.
    """
    # Reiniciar índice del DataFrame
    imu.reset_index(drop=True, inplace=True)

    # Calcular retrasos entre las muestras
    delays = imu['TS'].diff()

    # Identificar lapsos donde el retraso es mayor a 5 segundos
    lapse_threshold = pd.Timedelta(seconds=5)
    lapses = delays > lapse_threshold

    # Obtener índices de los lapsos
    end_indices = delays[lapses].index.to_numpy()

    # Crear los índices de segmentos de datos
    if len(end_indices) > 0:
        segments = [[0, end_indices[0]]]
        for i in range(1, len(end_indices)):
            segments.append([end_indices[i - 1] + 1, end_indices[i]])
        segments.append([end_indices[-1] + 1, len(imu)])
    else:
        segments = [[0, len(imu)]]

    # Interpolar o resamplear los segmentos de datos
    result_segments = []
    for start, end in segments:
        segment = imu.iloc[start:end].set_index('TS').astype(float)
        if interpolate:
            segment = resample(segment)
        result_segments.append(segment)

    return result_segments





class IMUs():
    def __init__(self, folder=None, name=None, imuwriter=None):
        self.imuwriter = imuwriter
        if name is not None:
            self.load_model(folder,name)
    def setup(self, cfg):
        self.folder = cfg.imumodel.folder
        self.model_name = cfg.imumodel.model
        self.model_cfg = cfg.imumodel.cfg
        self.batch_size = cfg.imu.batch_size
        self.scale = cfg.imu.scale
        self.resample = Resample(self.batch_size, cfg.imumodel.period)
        self.cfg = cfg
        # name = cfg.imu.imumodel
        # if load:
        #     self.load_model(cfg.imu.folder, cfg.imu.imumodel)
        return self

    def load_model(self,folder, name):
        try:
            model_file = folder + name + '.keras'
            cfg_file = folder + name + '.cfg'
            self.model = load_model(model_file)
            with open(cfg_file, 'rb') as file:
                aux = pickle.load(file)
                self.setup(aux['cfg'])
        except Exception as e:
            print(e)
            print('Error: name not found')

    def predict(self, imu, return_p=False):
        # imu
        #         TAG            TS   ax    ay    az    mod
        # 0     TAG000  1.695045e+09  0.1  0.03  0.98
        # 1     TAG000  1.695045e+09  0.1  0.03  0.98   ...
        # 2     TAG000  1.695045e+09  0.1  0.03  0.98
        imu_data = Imu_Data(self.cfg.imu.scale, self.cfg.imumodel.features)
        imu.TS = pd.to_datetime(imu.TS, unit='s')
        imu.sort_values(by='TS',inplace=True)
        grouped = imu.groupby(by='TAG')[['TS', 'ax','ay','az']]
        batches=[]
        tags_ = []
        index_ = []
        lapses_ =[]
        for tag, df in grouped: #for tag in tags:
            lapses = find_lapses(df, self.resample.resample)
            # lapses_.extend(lapses)
            for lapse in lapses:
                if len(lapse) >= self.batch_size:
                    lapse['TAG'] = tag
                    # lapse.set_index(['TAG'], append=True, inplace=True)
                    num_batches = len(lapse) - self.batch_size + 1
                    batches = batches + [lapse.iloc[i: i+ self.batch_size] for i in range(num_batches)]
                    lapses_.append(lapse)

        if batches:
            Xb = pd.concat(batches).set_index(['TAG'],append=True)
            X1 = np.asarray(Xb).reshape((-1, self.batch_size, 3))
            X = imu_data.add_features(X1)
            index = Xb.index[::self.batch_size]
            now=time.time()
            preds = self.model.predict(X)
            print('tf predict',time.time()-now)
            y = np.round(preds).astype(int).flatten() #np.argmax(preds, axis=1)
            df = pd.DataFrame(columns = ['ax','ay','az'], data = X1[:,0,:])
            df.set_index(index,inplace=True)
            df['fall'] = y
            if return_p:
                df['prob'] = preds
            return df, df.reset_index('TAG')
        return pd.DataFrame(), None



    def predict_imu_alerts(self, imu):
        if self.imuwriter:
            self.imuwriter.write(imu)
        preds, a1= self.predict(imu)
        if not a1.empty:
            alts = a1.groupby(by='TAG')['fall'].agg(lambda x: (x == 1).any())
            print(alts[alts==True].index.to_list())
            #retorna lista con nombres de TAG
            return alts[alts==True].index.to_list()
        return []

    def save_model(self, model):
        cfg = self.cfg
        try:
            model_file = cfg.project.folder + cfg.project.name + cfg.imu.imumodel
            model.save(model_file+'.keras')
            pkl_file = model_file + '.cfg'
            with open(pkl_file, 'wb') as file:
                pickle.dump({'cfg': cfg}, file)
        except:
            print('Error al guardar model')


class ImuDataWriter:
    def __init__(self, path, log):
        self.path = path
        self.log = log
        log.i("Raw data writer started and ready to write in " + path)
        if not ospath.exists(path):
            os.makedirs(path)
        pass
    def write(self, df):
        self.log.i(f'Logging a new batch of IMU information {df.TS.min()}')
        df['TS'] = df['TS'].apply(lambda x: f"{x:.3f}")
        grouped = df.groupby(by='TAG')
        for tag, group in grouped:
            f_name = f"{self.path}IMU_{tag}_{datetime.now().strftime('%Y-%m-%d')}.csv"
            group.to_csv(f_name, header=False, index=False, mode='a')
        return




if __name__ == "__main__":
    pass