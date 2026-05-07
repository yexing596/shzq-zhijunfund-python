#FROM shzq-zhijunfund-python_baseenv:v1
FROM 10.4.2.100:31204/fund-invest-research/shzq-zhijunfund-python_baseenv:v2

#COPY . .
COPY . /usr/orca/app

# supervisor
# RUN mkdir -p /usr/orca/app/logs/supervisor/
RUN mkdir -p /usr/orca/app/logs/
#COPY conf/supervisord.conf /etc/supervisor/supervisord.conf
COPY ./conf/supervisord.conf /etc/supervisor/supervisord.conf

# 容器暴露端口
EXPOSE 8200

# cmd
CMD ["/usr/local/bin/supervisord","-c","/etc/supervisor/supervisord.conf"]
# CMD ["tail","-f","/dev/null"]
