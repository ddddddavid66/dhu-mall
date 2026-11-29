FROM container-registry.oracle.com/oci_functions/python:3.12-dev AS build
WORKDIR /function
COPY requirements.txt .
RUN pip3 install --target /python --no-cache-dir -r requirements.txt
FROM container-registry.oracle.com/oci_functions/python:3.12
WORKDIR /function
COPY --from=build /python /python
COPY func.py .
ENV PYTHONPATH=/function:/python
ENTRYPOINT ["/python/bin/fdk", "/function/func.py", "handler"]
