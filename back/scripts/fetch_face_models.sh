#!/bin/sh
# Descarga los modelos de rostros para correr el backend fuera de Docker.
# (La imagen Docker ya los trae, verificados por checksum.)
set -eu
dir="$(dirname "$0")/../models"
mkdir -p "$dir"
fetch() {
  curl -fsSL -o "$dir/$2" "https://huggingface.co/opencv/$1/resolve/main/$2"
  echo "$3  $dir/$2" | sha256sum -c -
}
fetch face_detection_yunet   face_detection_yunet_2023mar.onnx   8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4
fetch face_recognition_sface face_recognition_sface_2021dec.onnx 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79
