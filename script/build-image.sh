#!/usr/bin/env bash

script_dir="$(dirname $(realpath $0))"
project_dir="$(dirname ${script_dir})"
docker_dir="${project_dir}/docker"
docker_file="${docker_dir}/Dockerfile"
IMAGE_NAME="shzq/shzq-zhijunfund-python-server"
echo build -t "${IMAGE_NAME}" -f "${docker_file}" ${project_dir}
docker build -t "${IMAGE_NAME}" -f "${docker_file}" ${project_dir}
