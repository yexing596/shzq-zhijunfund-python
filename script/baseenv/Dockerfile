FROM python:3.7.10

# docker build -t shzq-zhijunfund-python_baseenv:v1 .

RUN apt-get update && apt-get install --assume-yes apt-utils && \
    apt-get install -y locales  && \
    apt-get install -y python3-dev default-libmysqlclient-dev build-essential  && \
    rm -rf /var/lib/apt/lists/*


COPY . /root

ENV TZ=Asia/Shanghai

RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone

RUN localedef -i en_US -c -f UTF-8 -A /usr/share/locale/locale.alias en_US.UTF-8

ENV LANG=en_US.UTF-8

WORKDIR /usr/orca/app

COPY pip.conf /etc

COPY requirements.txt .

RUN pip install --upgrade pip

RUN pip install -r requirements.txt
