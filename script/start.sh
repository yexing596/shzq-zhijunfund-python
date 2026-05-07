#!/usr/bin/env bash

container_name="shzq-zhijunfund-python-server-$(date +%Y%m%d-%H%M%S)"
log_dir="/data/logs/zhijunfund"
IMAGE_NAME="shzq/shzq-zhijunfund-python-server"

function check_existed_container {
    container_name_prefix="shzq-zhijunfund-python-server"
    existed_container=$(docker ps -q -f name=${container_name_prefix})
    existed_images=$(docker images -q  zs/${container_name_prefix})

    if [ ! -z "${existed_container}" ];
    then
        echo "stop existed container ${existed_container}"
        docker stop ${existed_container}
        docker rm ${existed_container}
    fi
}

function check_none_image {
    existed_images=$(docker images|grep none|awk '{print $3 }')

    if [ ! -z "${existed_images}" ];
    then
       docker rmi $(docker images|grep none|awk '{print $3 }')
    else
       echo "none image is not existed"
    fi
}

check_existed_container

check_none_image

docker run   -m 16000M    -p 8200:8200    --network host                        \
    --name ${container_name}                                                    \
    -v ${log_dir}:/usr/orca/app/logs    --privileged=true                       \
    -d ${IMAGE_NAME}

