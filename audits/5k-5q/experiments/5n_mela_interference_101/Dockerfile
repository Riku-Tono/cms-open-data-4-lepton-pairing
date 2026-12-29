FROM rootproject/root@sha256:bfaf5e4c49e85eb9d79685a7f27a4b00f5b436d4d66144e96898933c7d627a7f

USER root
RUN dnf install -y \
      ca-certificates tcsh wget \
      gcc-toolset-12-gcc gcc-toolset-12-gcc-c++ gcc-toolset-12-gcc-gfortran \
 && dnf clean all

COPY JHUGenerator.v7.5.6.tar.gz /opt/JHUGenerator.v7.5.6.tar.gz
RUN cd /opt \
 && tar -xzf JHUGenerator.v7.5.6.tar.gz \
 && rm JHUGenerator.v7.5.6.tar.gz

ENV MELADIR=/opt/JHUGenerator.v7.5.6/JHUGenMELA/MELA
ENV MELA_ARCH=el9_amd64_gcc12
ENV MELA_LIB_PATH=/opt/JHUGenerator.v7.5.6/JHUGenMELA/MELA/data/el9_amd64_gcc12
ENV LD_LIBRARY_PATH=/opt/JHUGenerator.v7.5.6/JHUGenMELA/MELA/data/el9_amd64_gcc12:/opt/root/lib

WORKDIR /opt/JHUGenerator.v7.5.6/JHUGenMELA/MELA
RUN source /opt/rh/gcc-toolset-12/enable \
 && ./COLLIER/setup.sh -j4 \
 && tcsh ./data/retrieve.csh ${MELA_ARCH} mcfm_710 1 \
 && ./downloadNNPDF.sh
RUN source /opt/rh/gcc-toolset-12/enable && cd fortran && make -j4
ENV ROOFITSYS=/opt/root
RUN source /opt/rh/gcc-toolset-12/enable && make -j4 nopython

COPY mela_interference_101.cpp /analysis/mela_interference_101.cpp
RUN source /opt/rh/gcc-toolset-12/enable \
 && g++ -std=c++17 -O2 \
      -I${MELADIR}/interface $(root-config --cflags) \
      /analysis/mela_interference_101.cpp \
      -L${MELA_LIB_PATH} -lJHUGenMELAMELA -lmcfm_710 -ljhugenmela -lcollier -lMG_SMEFTsim_v1 \
      $(root-config --libs) -lMinuit -lRooFitCore -lRooFit -lgfortran \
      -Wl,-rpath,${MELA_LIB_PATH} \
      -o /analysis/mela_interference_101

WORKDIR /analysis
ENTRYPOINT ["/analysis/mela_interference_101"]
