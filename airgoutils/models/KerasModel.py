# -*- coding: utf-8 -*-
"""
Created on Mon Nov 25 17:14:57 2019

@author: Airfi
"""
import numpy as np
import pickle
import json
def load_pickle(name):
    with open(name + '.pdb', 'rb') as fpdb:
        return pickle.load(fpdb)

import pandas as pd

from .PredictionModel import PredictionModel
from keras.models import load_model as keras_load_model
from keras import backend as K
from keras.utils import to_categorical
from .RandomFeatures import RandomFourierFeatures

def Idxmax(x):
    y = K.argmax(x, axis=1)
    y = K.one_hot(K.cast(y, 'uint8'), num_classes=x.shape[1])
    return K.concatenate([x, y], axis=1)

def Idxmax(x):
    y = np.argmax(x, axis=1)
    y = to_categorical(y,num_classes=x.shape[1])
    return np.hstack([x, y])


class Model(PredictionModel):
    def __init__(self, name=None, **kwargs):
        # Super initializes the name and the logger
        super().__init__(name, **kwargs)

        # Try to read the needed parameters and fails if these are not available
        try:
            self.config_dict = load_pickle(self.name)
            self.model = keras_load_model(self.name + '.keras',
                                          custom_objects={'RandomFourierFeatures': RandomFourierFeatures})
            self.center_rssi = self.config_dict['center_rssi']
            self.var_rssi = self.config_dict['var_rssi']
            # self.sniffers = set(self.config_dict['sniffers'])
            self.label_encoder = self.config_dict['label_encoder']
            print(f"keras model label enconder:\n {self.label_encoder}")
            if self.label_encoder is not None:
                print(f"keras model label enconder classes:\n {self.label_encoder.classes_}")
            self.scaler = self.config_dict['scaler']
            try:
                self.cfg = self.config_dict['model_config']
            except:
                self.cfg = None
            if self.cfg:
                try:
                    self.busties_areas = dict(zip(self.cfg.busties.names,self.cfg.busties.areas))
                    self.busties_idx = [i for i in self.cfg.hardware.bases if i in self.cfg.busties.names]
                except:
                    self.busties_areas = None
                    self.busties_idx = None
            if self.logger is not None:
                self.logger.i("PDB file %s read successfully." % self.name)
        except ValueError as e:
            if self.logger is not None:
                self.logger.x(e)
            raise
        except KeyError as e:
            if self.logger is not None:
                self.logger.x(e)
            raise

        use_idxmax = self.config_dict.get('use_idxmax', False)
        use_max = False
        rssi_min = self.config_dict['rssi_min'] if self.config_dict['rssi_min'] < 0 else self.config_dict['rssi_min']*-1
        rssi_max = self.config_dict['rssi_max'] if self.config_dict['rssi_max'] else -5
        window = self.config_dict.get('window', None)
        super().set_preprocessed_config(use_max, rssi_min, rssi_max, window, use_idxmax=use_idxmax)

    def scale_man(self, x):
        return (x - self.center_rssi) / self.var_rssi

    @staticmethod
    def save(folder, name, model, rssi_min=-85, rssi_max=None, scaler=None, label_encoder=None,
             sniffers=None, center_rssi=None, var_rssi=None, window=None, model_config=None):
        config_dict = {'rssi_min': rssi_min, 'rssi_max': rssi_max, 'scaler': scaler, 'label_encoder': label_encoder,
                       'sniffers': sniffers, 'center_rssi': center_rssi, 'var_rssi': var_rssi, 'window': window,
                       'model_config' : model_config}
        with open(folder + name + '.pdb', 'wb') as handle:
            pickle.dump(config_dict, handle)

        from keras.models import save_model as keras_save_model
        keras_save_model(model, folder + name + '.keras')

    def transform(self, observation):
        if self.scaler is None:
            sc = self.scale_man(observation)
        else:
            sc = self.scaler.transform(observation)
        return sc

    def predict(self, observations, transform=True, df=False):
# observations
#         name      q0    q1    q2    q3    q4    q5  ...   q94   q95   q96   q97   q98   q99
# TAG                                         ...
# TAG000 -50.0   NaN -50.0 -50.0 -50.0   NaN  ... -50.0   NaN -50.0 -50.0   NaN   NaN
# TAG001 -50.0 -50.0   NaN -50.0 -50.0 -50.0  ... -50.0 -50.0   NaN -50.0   NaN -50.0
# TAG002 -50.0 -50.0 -50.0 -50.0 -50.0 -50.0  ...   NaN   NaN   NaN   NaN   NaN -50.0
# TAG003   NaN   NaN -50.0 -50.0 -50.0 -50.0  ...   NaN -50.0   NaN   NaN -50.0   NaN
        observations = observations.fillna(self.rssi_min).reset_index()
        busties = pd.DataFrame(columns=['TAG', 'area', 'p'])
        if self.busties_areas:
            thr = self.cfg.busties.threshold
            # thr = (thr -self.rssi_min) / (self.rssi_max-self.rssi_min )
            try:
                busties = observations[self.cfg.busties.names]
                mask = busties > thr
                IN_busties = busties[mask].idxmax(axis=1).dropna().to_frame().rename(mapper={0: 'name'}, axis=1)
                if not IN_busties.empty:
                    # busties['TAG'] = observations.TAG[busties.index]
                    IN_busties['area'] = IN_busties.name.map(self.busties_areas)
                    IN_busties['p'] = 5.
                    IN_busties['TAG'] = observations.TAG[IN_busties.index]
                    # observations = observations.loc[~observations.index.isin(IN_busties.index), :]
                if not observations.empty:
                    observations[self.cfg.busties.names] = self.cfg.modeling.min_rssi
            except:
                print("error busties")
        if not observations.empty:
            # tags = observations.index
            # index = observations.index
            # observations = observations[self.cfg.hardware.bases]
            if transform:
                x = self.transform(observations.iloc[:,1:].values)
            else:
                x = observations.iloc[:, 1:].values
            p = self.model.predict(x)
            y = np.argmax(p, axis=1)
            p = np.max(p, axis=1).round(1)
            observations['area'] = self.label_encoder.inverse_transform(y).astype(int)
            observations['p'] = p
            preds = observations[['TAG', 'area', 'p']]
            try:
                preds = pd.concat([preds,IN_busties]).sort_index()
            except:
                pass
        else:
            preds = IN_busties

        preds.area = preds.area.astype(int)
        if df:
            return preds[['TAG', 'area', 'p']]
        else:
            return preds[['TAG', 'area', 'p']].values

    def predict_to_json(self, df, transform = True, period = 5 ):
        # df columns ['TS','TAG','base','baseloc','rssi']
        # recibe un dataframe con las medidas observadas
        # realiza las predicciones
        # devuelve un json con una lista de dos objetos: observations y predictions
        # observations: columns ['TS', 'base1' ....]
        # se eliminan las columnas con todo NA
        # predictions: columns ['TS', 'area','p']

        df.columns = ['TS','TAG','base','baseloc','RSSI']
        tag = df.iloc[0,1]
        df.TS = pd.to_datetime(df.TS, unit='s')
        rssi_min = self.cfg.modeling.min_rssi
        df.RSSI = df.RSSI.clip(rssi_min)
        df1 = df[['TS','baseloc','RSSI']].pivot(columns='baseloc', values='RSSI').groupby(by=df.TS).mean().set_index('TS',drop=True)
        df2 = df1.rolling(str(self.cfg.modeling.window) + 's').max().fillna(rssi_min).iloc[::period]
        empty = pd.DataFrame(columns = self.cfg.hardware.bases)
        observations = pd.concat([empty, df2], axis=0)
        observations['TAG'] = tag
        observations['TS'] = df.TS
        observations[observations==rssi_min] = pd.NA
        observations.dropna(axis=1, how='all', inplace=True)
        # preds[['TAG', 'area', 'p ']]
        predictions = self.predict(observations, transform, df=True)
        predictions['TS'] = df2.index
        predictions.drop(columns='TAG')
        odict = observations.to_dict(orient='split'); del odict['index']
        pdict = predictions.to_dict(orient='split'); del pdict['index']
        bulk = [odict, pdict]
        Json = json.dumps(bulk)
        # Json es un lista con 2 DataFrames
        # cada dataframe se serializa con el tipo to_dict(orient='split')
        # tiene el 'index', las 'columns, y un array con los datos
        # data1 = pd.DataFrame(data=np.random.random(size=(3,3)),columns=['c1','c2','c3'])
        #        c1        c2        c3
        # 0  0.747003  0.593446  0.949852
        # 1  0.105682  0.967791  0.706387
        # 2  0.797663  0.249850  0.580374
        # {'index': [0, 1, 2],
        # 'columns': ['c1', 'c2', 'c3'],
        # 'data': [ [0.7470034086922521, 0.5934456159450832, 0.9498517847088278],
        #           [0.10568192043628444, 0.9677907704520977, 0.7063874881921848],
        #           [0.7976628420589782, 0.24985031880765973, 0.5803739440531891]]}

        return Json

