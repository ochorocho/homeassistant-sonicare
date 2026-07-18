ARG BUILD_FROM
FROM ${BUILD_FROM}

ENV LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1

# bleak talks to BlueZ over D-Bus using the pure-python dbus-fast backend, so no
# compiler or system BlueZ development libraries are needed here.
RUN apk add --no-cache python3 py3-pip

COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt

COPY run.sh /run.sh
COPY sonicare_bridge.py /sonicare_bridge.py
RUN chmod a+x /run.sh

CMD ["/run.sh"]
