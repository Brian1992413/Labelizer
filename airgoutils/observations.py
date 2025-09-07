import pandas as pd
import time
import numpy as np
from airgoutils.measure import MeasureBLE
from airgoutils.communication.gwvendors.minew import decode_acceleration
from airgoutils.logfile.file_logger import Logger

def angle2xyz(angle):
    phi, theta = angle.phi, angle.theta
    phi = (phi * np.pi / 180)
    theta = (theta * np.pi / 180)
    df = pd.concat([np.sin(phi) * np.cos(theta),
                    np.sin(phi) * np.sin(theta),
                    np.cos(phi)], axis=1)
    df.columns = ['x', 'y', 'z']
    return df


class Buffer():
    def __init__(self, buflen, period, window, acc_period, acc=False):
        # buflen: longitud del buffer
        # period: tiempo entre predicciones de localizacion
        # acc_period: tiempo entre deteccion de caidas
        # window: ventana de datos de prediccion de localizacion
        # acc: se requiere deteccion de caidas ?
        self.buflen = buflen
        self.ptr = 0
        self.TS = np.ndarray(shape=(buflen), dtype=float)
        self.data = np.ndarray(shape=(buflen, 6), dtype=float)
        self.names = np.ndarray(shape=(buflen, 2), dtype='U25')
        self.acc = acc
        self.period = period
        self.window = window
        self.acc_period = acc_period
        self.acc_data = np.ndarray(shape=(buflen, 3), dtype=float)
        self.save_period = time.time() - self.period

    def append(self, ts, names, data):
        # (measure.ts, [measure.mac, base], measure.rssi, measure.acc_raw)
        self.TS[self.ptr] = ts
        self.data[self.ptr] = data
        self.names[self.ptr] = names
        self.incrptr()

    def incrptr(self):
        i = self.ptr + 1
        self.ptr = 0 if i == self.buflen else i

    def to_df(self, now, what='rs'):
        # what: 'rs' or 'acc'
        if what == 'imu':
            mask = (now >= self.TS) & (self.TS > now - self.acc_period - 2)
            data = np.hstack([self.TS[mask].reshape(-1,1),
                              self.names[mask, :],
                              self.data[mask, -3:]])
            df = pd.DataFrame(data, columns=['TS','TAG', 'base', 'ax', 'ay', 'az'])
            df[['TS','ax', 'ay', 'az']] = df[['TS','ax', 'ay', 'az']].astype(float).dropna()
            df = df.dropna()
            # puesto que buffer es ciclico, las medidas pueden estar desordenadas. sort_index
            df_acc = df.loc[:, ['TS', 'TAG', 'base', 'ax', 'ay', 'az']]
            return df_acc
        elif what == 'rs':
            mask = (now >= self.TS) & (self.TS > now - self.window)
            data = np.hstack([self.names[mask, :], self.data[mask, :-3]])
            df = pd.DataFrame(data,
                              columns=['TAG', 'base', 'rs', 'phi', 'theta'],
                              index=self.TS[mask])
            df[['rs', 'phi', 'theta']] = df[['rs', 'phi', 'theta']].astype(float)
            # puesto que buffer es ciclico, las medidas pueden estar desordenadas. sort_index
            df_loc = df.loc[:, ['TAG', 'base', 'rs', 'phi', 'theta']].sort_index().reset_index(drop=True)
            return df_loc
        elif what == 'save':
            mask = (now >= self.TS) & (self.TS > self.save_period)
            self.save_period = now - self.period
            data = np.hstack([self.names[mask, :], self.data[mask, :-5]])
            df = pd.DataFrame(data,
                              columns=['TAG', 'base', 'rs'],
                              index=self.TS[mask])
            # puesto que buffer es ciclico, las medidas pueden estar desordenadas. sort_index
            df_loc = df.loc[:, ['TAG', 'base', 'rs']].sort_index().reset_index().rename(columns={"index": "TS"})
            df_loc['TS'] = df_loc['TS'].round(decimals=2)
            return df_loc



class Observations():
    # baseslocation: lista con las baseslocation
    # scaler: [ True: realiza fit (-85,-5), scaler: None no transforma, scaler: realiza transform ]
    # aoabases: subconjunto que son aoa
    # period: tiempo de calculo de posicion
    # window: se ultiza solo para localizacion. Ventana de computo.
    # ntags: se utiliza para definir la memoria del buffer
    # tag_period = .1, En sec, cada cuanto se emite
    # imu_period = 30, En sec, periodo de calculo. Se añadira algun segundo mas para solape.
    # bases_seen_per_tag = 10):
    def __init__(self,
                 baseslocation,
                 scaler=None,
                 aoabases=[],
                 window=20,
                 period=30,
                 rs_min=-85,
                 rs_max=-5,
                 n_tags=200,
                 tag_period=.1,
                 imu_period=30,
                 bases_seen_per_tag=10,
                 logger = None) :
        self.baseslocation = pd.DataFrame(baseslocation,
                                          columns=['mac', 'baseloc_name', 'area'])[['mac', 'baseloc_name']]\
                             .set_index('mac')\
                             .rename(columns={"baseloc_name": "name"})
        self.log = logger
        self.scaler = scaler

        self.aoabases = aoabases
        self.mix = pd.MultiIndex.from_product([self.baseslocation.index,
                                               ['rs', 'x', 'y', 'z']])
        # midx = pd.MultiIndex.from_tuples(cols)
        self.slicer = pd.IndexSlice
        # ncols = len(aoabases * 2) + len(baseslocation)

        buf_len = int(n_tags * bases_seen_per_tag * max(window, imu_period + 2) * 1.3 * 1 / tag_period)
        self.buffer = Buffer(buf_len, period, window, imu_period)
        self.window = window
        self.period = period
        self.rs_min = rs_min
        self.rs_max = rs_max
        self.imu_period = imu_period

    def append(self, base, measure):
        # ts, tag, base, data
        # seen_tags.append(measure.ts, measure.name, queue_data.base, measure.rssi)
        # cols = ['rs','phi','theta'] if base in self.aoabases else ['rs']
        phi, theta = 0, 0
        self.buffer.append(measure.ts,
                           [measure.mac, base],
                           [measure.rssi, phi, theta] + decode_acceleration(measure.acc_raw))
    def get_current_window(self, t_now, what):
        # seleccionar 'rs' o 'acc'
        x = self.buffer.to_df(t_now, what)
        if what == 'rs':
            df = x
            df.rs = df.rs.clip(lower=self.rs_min, upper=self.rs_max)
            df['name'] = df.base.map(self.baseslocation.name.to_dict())
            df = df.drop(columns='base')
            # if df is empty, there is no 'rs'
            try:
                df = df.set_index(['name', 'TAG'], append=True).unstack(level=1)['rs'].droplevel(level=0)
                df = df.reindex(self.baseslocation.name, axis=1)
                return df
            except:
                return df

        elif what == 'imu':
            df_acc = x
            idx = df_acc.groupby(by=['TAG', 'base']).size().groupby('TAG').idxmax()
            df_acc.set_index(['TAG', 'base'], inplace=True)
            return df_acc.loc[idx.values, :].droplevel(1).reset_index()
        elif what == 'save':
            df = x
            df['name'] = df['base'].map(self.baseslocation.name.to_dict())
            return df[['TS','TAG','base','name','rs']]


    def aggregate(self, df):
        grouper = df.groupby(by=['TAG'])
        rs = grouper.agg('max') #.droplevel(1, axis=1)
        # if self.scaler:
        #     rs = self.scale(rs)
        if not self.aoabases:
            return rs
        else:
            aoa = grouper.agg('last').loc[:, self.slicer[:, ['phi', 'theta']]]
            aux = angle2xyz(aoa.stack(level=0).astype(float))
            d1 = aux.unstack('name').swaplevel(axis=1).sort_index(axis=1, level=0)
            return pd.concat([rs, d1], axis=1).fillna(0)
    def get_observations(self, t_now, what='rs'):
        # si what=='rs' retorna :
        # - si aoabases = [] retorna indice con baseslocation
        # - si aoabases != [] retorna multiindice
        try:
            if what=='rs':
                aux = self.get_current_window(t_now, what)
                #TODO atento he quitado aux.empty
                ret = self.aggregate(aux) #if not aux.empty else None
            elif what=='imu':
                aux=self.get_current_window(t_now,what)
                ret = aux
        except ValueError:
            print(f"Observations Error")
            self.log.x(f"Error in get_observations")
            return
        return ret
    def get_raw_buffer(self, now):
        return self.get_current_window(now, 'save')
    def scale(self, rs):
        rs.loc[:, :] = self.scaler.transform(rs.values)
        rs = rs.fillna(0)
        return rs


if __name__ == "__main__":
    import warnings

    warnings.filterwarnings('ignore')
    qs = 100  # numero de bases
    baseslocation = list(zip(['mac' + str(i) for i in range(qs)],
                             ['q' + str(i) for i in range(qs)],
                             [i for i in range(qs)]))
    aoabases = [] # ['q'+str(i) for i in range(9)]
    O = Observations(baseslocation, scaler= False, aoabases= aoabases, window=15, period=45, imu_period=15)

    now = time.time()
    # emula 45 segundos
    t = now
    for i in range(45):  # Ventana en decimas de segundo
        for j in range(100):  # NUmero de TAGs
            bases = np.random.choice(O.baseslocation.index, size=10, replace=False).tolist()
            for base in bases:
                for k in range(10):
                    measure = MeasureBLE(t)
                    measure.mac = 'TAG' + format(j, '03d')
                    measure.rssi = -50
                    measure.acc_raw = '0019000700FA'
                    O.append(base, measure)

        t = t + 1

    now = time.time()
    y = O.get_current_window(t, what='imu')
    agg = O.get_observations(t)
    now2 = (time.time() - now)
    print(now2)
