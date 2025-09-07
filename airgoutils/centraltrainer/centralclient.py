from flask import Flask, request, send_file, jsonify
import zipfile
import os, sys, shutil
from airgoutils.helpers.configs import Config
import datetime

config_file = sys.argv[1]
cfg = Config(parse_passwords=False).read_file('configs/' + config_file)

working_dir = cfg.centraltrainer_client.client_sniffings_dir
zip_dir = cfg.centraltrainer_client.client_zip_dir
zip_name = cfg.centraltrainer_client.zip_name
models_dir = cfg.centraltrainer_client.client_models_dir

app = Flask(__name__)
# Ruta para recibir la solicitud con los nombres de archivos
@app.route('/sniffings', methods=['POST'])
def recibir_archivos():
    data = request.json
    new_files = data['new_files']

    with zipfile.ZipFile(zip_dir+zip_name, 'w') as zipf:
        for f in new_files:
            file = working_dir+f
            if os.path.exists(file):
                zipf.write(file, arcname=f)
            else:
                print('files not found:', f)
    #TODO enviar un mensaje con los fichero que NO han encontrado.
    return send_file(zip_dir+zip_name, as_attachment=True)

def backup_fichero(archivo_original):
    # Obtén la hora actual y formateala
    fecha_hora_actual = datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

    # Construye el nuevo nombre del archivo
    nuevo_nombre = f'{archivo_original}.{fecha_hora_actual}'

    # Renombra el archivo
    shutil.copyfile(archivo_original, nuevo_nombre)
    return
@app.route('/send_model', methods=['POST'])
def recibir_modelos():
    # Asumiendo que los archivos se envían como parte de un formulario multipart (form-data)
    if 'model.h5' not in request.files or 'model.pdb' not in request.files:
        return jsonify({"error": "Archivos model.h5 y model.pdb requeridos"}), 400

    model_h5 = request.files['model.h5']
    model_pdb = request.files['model.pdb']
    # Guardar los archivos en el directorio deseado
    model_h5.save(os.path.join(models_dir, 'model.h5'))
    model_pdb.save(os.path.join(models_dir, 'model.pdb'))
    # Copiar con fecha como backup:
    backup_fichero(os.path.join(models_dir, 'model.h5'))
    backup_fichero(os.path.join(models_dir, 'model.pdb'))

    return jsonify({"mensaje": "Modelos recibidos correctamente!"})

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=int(cfg.centraltrainer_client.port))
