# Camera configuration

Tapo cameras are IP devices. EdgeSight never treats them as USB webcams.

C200 and C100 both expose RTSP after a camera account is created, but stream resolution, concurrent-client limits, and firmware behaviour can differ. Verify each camera on its own firmware instead of copying settings blindly.

## Create a camera account

RTSP uses a **camera account**, not the TP-Link ID used to sign in to the Tapo app.

1. Open the Tapo app and select the camera.
2. Open Device Settings → Advanced Settings → Camera Account.
3. Accept the notice and create a username and password (6–32 characters).
4. Use a unique password. Repeat for each camera if you want separate credentials.

Official guide: [How to View Tapo Camera on PC, NAS, or NVR Using RTSP/ONVIF](https://www.tp-link.com/us/support/faq/2680/).

## Find the camera IP

Use the Tapo app Device Info page or the router DHCP list. A DHCP reservation keeps the RTSP URL stable.

## RTSP URLs

TP-Link documents this pattern for Tapo cameras:

```text
rtsp://USERNAME:PASSWORD@CAMERA_IP:554/stream1
rtsp://USERNAME:PASSWORD@CAMERA_IP:554/stream2
```

- `stream1` is the high-quality stream.
- `stream2` is the standard-quality stream.
- Default RTSP port is 554.

Put the full URL in the environment variable named by `stream_url_env`. Do not put credentials in YAML.

If the password contains `@`, `:`, `/`, or other reserved characters, URL-encode them.

Start with `stream2` if `stream1` is unstable, already in use, or limited by firmware. Confirm the actual resolution with `ffprobe` rather than assuming C200 and C100 match.

## Model and firmware caveats

- Wired Tapo cameras generally support RTSP/ONVIF after a camera account is created. Battery cameras often do not.
- Tapo Care, microSD recording, and third-party RTSP/NVR use share limited stream resources. If a stream fails, stop other consumers and retry.
- Firmware can change concurrent-client behaviour. A C200 on one firmware may allow a second `stream1` client while another build does not. Test the camera you actually have.
- Keep cameras and the Pi on a trusted LAN. RTSP is not meant for exposure to the public internet.

## FFmpeg checks

Replace the URL locally. These commands print stream details; they still contain credentials in your shell history, so prefer a short-lived terminal and avoid logging the command.

```bash
ffprobe -rtsp_transport tcp -i "$TAPO_C200_RTSP_URL"
ffmpeg -rtsp_transport tcp -i "$TAPO_C200_RTSP_URL" -frames:v 1 -f image2 data/samples/ffmpeg_c200.jpg
```

Then run the project diagnostic, which redacts the URL in logs:

```bash
source .venv/bin/activate
python scripts/test_camera_stream.py --url-env TAPO_C200_RTSP_URL --save data/samples/c200.jpg
python scripts/test_camera_stream.py --url-env TAPO_C100_RTSP_URL --save data/samples/c100.jpg
```

## EdgeSight camera YAML

```yaml
cameras:
  - id: camera_01
    name: Tapo C200
    enabled: true
    stream_url_env: TAPO_C200_RTSP_URL
    target_fps: 5
  - id: camera_02
    name: Tapo C100
    enabled: true
    stream_url_env: TAPO_C100_RTSP_URL
    target_fps: 5
```

- `id` is stable and unique.
- `enabled: false` keeps the camera listed without opening a stream.
- `target_fps` limits how often EdgeSight samples the latest frame. It does not reconfigure the camera encoder.

## Connection troubleshooting

1. Ping the camera IP from the Pi or development computer.
2. Confirm the camera account username and password, not the Tapo app login.
3. Try `stream2` if `stream1` opens and then stalls.
4. Close the Tapo app live view and any NVR while testing a single client.
5. Restart the camera after changing the camera account.
6. Check that a firewall is not blocking TCP 554 on the LAN.
7. If OpenCV fails and `ffprobe` works, keep `rtsp_transport` on TCP (EdgeSight already requests TCP).
8. Read EdgeSight logs. Connection errors include the camera id and a redacted URL.

A failed camera stays in reconnect backoff. Other cameras and `GET /health` continue to run.
