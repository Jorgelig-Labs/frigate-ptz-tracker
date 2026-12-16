# go2rtc v1.9.15 + parche de PTZ local para camaras Xiaomi (MISS cmd 0x112).
#
# Build (desde la raiz del repo, el contexto debe incluir patches/):
#   docker build -f go2rtc/Dockerfile -t local/frigate-ptz-go2rtc:1.9.15 .
#
# El binario se compila con CGO_ENABLED=0 (estatico) y se copia sobre la imagen
# oficial alexxit/go2rtc, que ya trae ffmpeg, tini, etc.

ARG GO_VERSION=1.26
ARG GO2RTC_VERSION=v1.9.15
ARG BASE_IMAGE=alexxit/go2rtc:1.9.15

FROM golang:${GO_VERSION}-alpine AS build
ARG GO2RTC_VERSION
RUN apk add --no-cache git ca-certificates
WORKDIR /src
RUN git clone --depth 1 --branch "${GO2RTC_VERSION}" https://github.com/AlexxIT/go2rtc.git .

COPY patches/xiaomi-ptz.patch /tmp/xiaomi-ptz.patch
RUN git apply --check /tmp/xiaomi-ptz.patch && git apply /tmp/xiaomi-ptz.patch

# Audio clock fix: the synthetic audio RTP clock restarted at 0 on every producer reconnect while the
# video kept the camera clock (A/V offset of minutes in long-lived consumers such as Frigate record).
# See docs/audio-fix.md.
COPY patches/xiaomi-audio-ts.patch /tmp/xiaomi-audio-ts.patch
RUN git apply --check /tmp/xiaomi-audio-ts.patch && git apply /tmp/xiaomi-audio-ts.patch

# Con CGO_ENABLED=0 Go rechaza paquetes con archivos .c; estos dos helpers solo
# sirven para generar constantes y deben llevar "//go:build ignore".
# (v1.9.15 ya lo trae; esto es solo un seguro idempotente).
RUN for f in pkg/alsa/device/asound_arch.c pkg/v4l2/device/videodev2_arch.c; do \
      [ -f "$f" ] || continue; \
      head -n1 "$f" | grep -q 'go:build ignore' || sed -i '1i //go:build ignore' "$f"; \
    done

ENV CGO_ENABLED=0 GOTOOLCHAIN=local
RUN go build -trimpath -ldflags "-s -w" -o /out/go2rtc . && /out/go2rtc --version

FROM ${BASE_IMAGE}
COPY --from=build /out/go2rtc /usr/local/bin/go2rtc
RUN chmod +x /usr/local/bin/go2rtc
LABEL org.opencontainers.image.title="frigate-ptz go2rtc" \
      org.opencontainers.image.description="go2rtc v1.9.15 + Xiaomi local PTZ patch" \
      org.opencontainers.image.licenses="MIT"
