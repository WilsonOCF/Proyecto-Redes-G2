# Edge = nginx mainline + ethtool, para apagar offloads (TSO/GSO/GRO) al arrancar.
FROM nginx:mainline
RUN apt-get update && apt-get install -y --no-install-recommends ethtool \
 && rm -rf /var/lib/apt/lists/*
COPY arranque.sh /arranque.sh
ENTRYPOINT ["sh", "/arranque.sh"]
CMD ["nginx", "-g", "daemon off;"]
