FROM public.ecr.aws/lambda/python:3.11

# Install build tools needed by Prophet (cmdstanpy/cmdstan)
RUN yum install -y cmake gcc gcc-c++ make && yum clean all

# Upgrade pip
RUN pip install --upgrade pip

COPY requirements.txt ${LAMBDA_TASK_ROOT}/
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY app.py ${LAMBDA_TASK_ROOT}/
COPY adjacency_ml.py ${LAMBDA_TASK_ROOT}/
COPY seasonal_ml.py ${LAMBDA_TASK_ROOT}/
COPY conversion_ml.py ${LAMBDA_TASK_ROOT}/

CMD ["app.handler"]
