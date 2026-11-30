# 3. Quest controller-pose publisher

Publishes 6DoF Meta Quest **controller** poses as ROS 2 `PoseStamped` topics:

```
Quest (WebXR) -> CloudXR runtime -> headless OpenXR session
              -> isaacteleop ControllerTracker -> quest_pose_node -> ROS 2 topics
```

## 3.1 Run the node

Inside the container (`mtele`):

```bash
ros2 run quest_pose_publisher quest_pose_node --ros-args \
    -p hand:=both -p pose_source:=aim -p cloudxr_accept_eula:=true
```

Or via the launch file:

```bash
ros2 launch quest_pose_publisher quest_pose.launch.py \
    hand:=both pose_source:=aim cloudxr_accept_eula:=true
```

Then connect through the **Isaac Teleop Web Client** — see
[3.5 Connecting the web client](#35-connecting-the-web-client). The node loops on
`No XR client connected yet (Failed to get OpenXR system: -35)` until a client
attaches; that is expected.

If it instead dies immediately with `RuntimeError: CloudXR runtime failed to
start within 30s` / `OSError: libvulkan.so.1: cannot open shared object file`,
you are in the non-GPU container — see
[2.6 Troubleshooting](2_docker.md#26-troubleshooting).

## 3.2 Inspect the output

```bash
ros2 topic echo /quest_pose_publisher/controller_pose_right
ros2 topic hz   /quest_pose_publisher/controller_pose_right
```

Measured rate sits a little under `publish_rate_hz` (~55 Hz at the 60 Hz default):
the loop sleeps a fixed `1/rate` *after* `session.update()` and the publishes, so
the period is sleep + work.

`joy_*` and `controller_pose_*` are **not** gated together. `_publish_controller`
publishes Joy for every frame in which the controller exists, but skips the pose
whenever the selected `pose_source` reports `is_valid == False`
([`quest_pose_node.py`](../quest_pose_publisher/quest_pose_publisher/quest_pose_node.py)).
A silent `controller_pose_left` alongside a healthy `joy_left` therefore means
*connected but untracked*, not disconnected — see [3.6](#36-troubleshooting).

## 3.3 Parameters

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `hand` | `right` | `left` \| `right` \| `both` |
| `pose_source` | `grip` | `grip` (hand-grip frame) \| `aim` (pointing ray) |
| `frame_id` | `quest_world` | `header.frame_id` on published poses |
| `publish_rate_hz` | `60.0` | XR/publish loop rate |
| `cloudxr_accept_eula` | `false` | Must be `true` to launch the CloudXR runtime |
| `cloudxr_install_dir` | `~/.cloudxr` | CloudXR runtime install dir (mounted from host) |
| `cloudxr_setup_oob` | `false` | Out-of-band (USB) headset setup |
| `cloudxr_usb_local` | `false` | USB-local mode (requires `cloudxr_setup_oob`) |

## 3.4 Coordinate frames

Poses are converted from OpenXR (Y-up: +X right, +Y up, -Z forward) to ROS
REP-103 (Z-up: +X forward, +Y left, +Z up) in `frame_convert.py`. This aligns
axes, not the world origin — verify in RViz and add a yaw offset if the
operator's "forward" is rotated (see `apply_yaw_offset`).

## 3.5 Connecting the web client

The client is served by the CloudXR WSS proxy on port **48322**. Its stock
settings fail on this host (see [3.6](#36-troubleshooting)), so use the seeded
URL below — the client reads its settings from `window.location.search`, so the
query string must come **before** the `#`:

```
https://192.168.0.100:48322/client/?codec=h264&maxStreamingBitrateMbps=80&perEyeWidth=1024&perEyeHeight=1024&deviceFrameRate=72#/real/gear/headless
```

Substitute this host's own IP. Accept the self-signed certificate
(`~/.cloudxr/certs/server.crt`) via **Advanced → Proceed**; if the page shows a
🔒 cert-acceptance link, open and accept that one too, then reload.

| Query param | Value | Why |
|-------------|-------|-----|
| `codec` | `h264` | the default `av1` is rejected by the server |
| `maxStreamingBitrateMbps` | `80` | the default `150` exceeds the server's 100 Mbps cap |
| `perEyeWidth` / `perEyeHeight` | `1024` | the default 2048x1792 packs to 4096x4032, which the encoder refuses |
| `deviceFrameRate` | `72` | lighter than the default 90 |

Width must be a multiple of 16, height a multiple of 64, both ≥ 128. The full
parameter list is `URL_PARAMS` in the client's `bundle.js`. **Nothing is
persisted** — reopening the bare `/client/` URL restores the failing defaults.

The `#/real/gear/headless` teleop path sets `headless: true`, which suppresses
the client's WebGL renderer and forces VR mode. It matches a node that never
submits frames, but note it does *not* disable server-side video encoding.

The resolution params do take effect — the server logs the packed frame, which is
2x the per-eye width and 2.25x the per-eye height:

```
VideoSender  Client requested an unknown streaming format 2048x2304@90hz!
```

`deviceFrameRate` is the exception: the negotiated format stays at **90 Hz**
whatever you pass, observed with both IWER and a real Quest 2 (whose native
refresh is 72 Hz). Harmless — no encoder failure follows — but do not read
`@90hz` in the log as proof the query string was dropped; check the resolution
instead.

### With a real headset

Open the URL in the **Quest's own browser**, with the headset on the same subnet
as this host. A desktop browser has no XR device and will not enter immersive
mode.

Verified end to end on Jetson Thor with a **Quest 2** at `192.168.0.101`. A good
connection looks like this — first the proxy logs the *headset's* address:

```bash
grep Proxying $(ls -t ~/.cloudxr/logs/wss.*.log | head -1)
# Proxying ('192.168.0.101', 33274) -> ws://localhost:49100/sign_in?peer_id=...
```

An address equal to this host's own IP means the page is open on the host, not in
the headset. Then both controllers register in `cxr_server.*.log`:

```
INFO [registerController]      Controller 'Quest Touch Plus Left' was successfully registered!
INFO [registerController]      Controller 'Quest Touch Plus Right' was successfully registered!
INFO [processControllerEquip]  Equipping controller: 'Quest Touch Plus Left' (0) in slot: 'hand/left'
INFO [processControllerEquip]  Equipping controller: 'Quest Touch Plus Right' (1) in slot: 'hand/right'
```

and `controller_pose_right` runs at ~55 Hz with position and orientation that
change as the controller moves. The runtime still logs `Unsupported GPU
detected!` for Thor (see [3.6](#36-troubleshooting)); it streams anyway.

For headset reachability checks — including a Quest that drops off the network
whenever it is not worn — see
[1.4 CloudXR networking](1_setup.md#14-cloudxr-networking).

### Without a headset — IWER emulator

If no headset is available, open the same URL in a desktop browser on a machine
**with internet access**. When `navigator.xr` reports no immersive support, the
client falls back to [IWER][iwer] (fetched from `unpkg.com`), which emulates a
Quest 3 with both controllers. Verified working in Firefox on this host: a
session held for 72 minutes with all four topics publishing at ~54 Hz.

The emulated controllers sit at a fixed rest pose until you move them from the
IWER DevUI overlay, so `controller_pose_*` publishes constant values and every
`joy_*` axis and button reads zero. That is the emulator idling, not a broken
pipeline — to test motion end to end, drive a controller from the DevUI.

Use the DevUI's per-axis handles / numeric fields, in small steps. A click-drag
in the empty 3D view is interpreted as a large translation and throws the device
out of view — an observed case left `controller_pose_left` publishing a rock-steady
`z = -76.02` (77.5 m below its rest height) while the right controller stayed at
its default `(0.400, -0.250, 1.500)`. The controller had not disconnected: it was
still registered and still publishing at rate. Reload the client page to get a
fresh IWER instance with default device poses.

**If a controller starts jumping around in the web UI**, disconnect and
reconnect **both** controllers: click the red ✕ in the header of the
`Controller [L]` and `Controller [R]` panels (bottom corners of the page), then
click the plug icon that replaces it to reconnect each one. This clears the
jumping. While a controller is disconnected its 3D gizmo is hidden and both of
its topics (`controller_pose_*` and `joy_*`) go silent, so do not mistake that
for a crash — they resume on reconnect. The ↺ "Reset device transforms" button
in the top toolbar only restores poses; it does not reconnect a controller.

[iwer]: https://github.com/meta-quest/immersive-web-emulation-runtime

## 3.6 Troubleshooting

### `controller_pose_*` is silent but `joy_*` publishes

The controller is connected and sending inputs, but the selected `pose_source`
reports an invalid pose, so `_controller_to_msg` returns `None` and nothing is
published for that hand (see [3.2](#32-inspect-the-output)). Confirm which of the
two is happening:

```bash
ros2 topic hz /quest_pose_publisher/controller_pose_left   # no output at all
ros2 topic hz /quest_pose_publisher/joy_left               # ~55 Hz
```

With a real headset this is normal for a controller the headset cannot see:
lying on a desk, face-down, covered by a hand, or outside the tracking cameras'
view. Pick it up and move it into view. Taking the headset off does the same
thing to **both** hands at once — an observed state had `joy_left` at 56.2 Hz and
`joy_right` at 55.4 Hz with neither pose topic publishing, the session still
connected throughout.

If a controller is genuinely off or asleep the input source disappears entirely
and both of its topics go silent, since `data is None` short-circuits before Joy
is published. So: Joy but no pose = untracked; neither = gone.

### "Immersive mode not supported" — CONNECT stays disabled

The client checks `isSessionSupported()` for both `immersive-vr` and
`immersive-ar`; if both are false it tries the IWER fallback, and if that also
fails it shows this error. Causes, most likely first:

- **The page is open on this host, not in the headset.** The WSS proxy logs every
  client's source address — if it is this host's own IP, no headset is involved:
  ```bash
  grep Proxying ~/.cloudxr/logs/wss.*.log   # "Proxying ('<client-ip>', <port>) -> ..."
  ```
- **The headset is not on this subnet.** `ip neigh show dev <lan-iface>` should
  list it; entries stuck at `INCOMPLETE` mean nothing answered ARP, and `FAILED`
  for *every* address on the subnet usually just means the headset is asleep —
  see [1.4](1_setup.md#14-cloudxr-networking).
- **Router AP / client isolation**, which blocks wireless-to-wired traffic even
  within one subnet.
- **IWER could not load** — no route to `unpkg.com`.

### "CloudXR session stopped: Streaming error (Error code: 0xF22300)"

Controllers register, then the session dies within a second: the NVENC encoder
failed on the first frame. From `~/.cloudxr/logs/cxr_streamsdk.*.log`:

```
(W) ConfigHandlerFun  vqos.bw.maximumBitrateKbps (150000) too high! Expected range (0, 100000).
(E) NvBitstreamParse  Unsupported Video Codec 2
(W) VideoSender       Client requested an unknown streaming format 4096x4032@90hz!
(M) NvEnc12VideoEnco  Changing encoder resolution to 0 x 0.
(E) NvEnc12VideoEnco  Failed to lock bitstream buffer (NV_ENC_ERR_INVALID_PARAM).
(M) FrameProcessor    Stream:0 Finished with status STATUS_RUNNING after capturing 1 frames.
(W) NvscStreamingSes  Terminated unintentionally with reason 0x9408
```

Three independent problems, all fixed by the seeded URL in
[3.5](#35-connecting-the-web-client): codec 2 is AV1 (rejected), the bitrate is
over the server cap, and the packed frame is too large. The runtime also warns
`The GPU with device ID 11008 is not white-listed` — Thor is not in CloudXR
6.2's supported-GPU list, so encoder paths here are off the beaten track.

After a failed session the server's peer map can wedge
(`PeerConnector: ... reconnect mismatch: reconnecting=1, peerInMap=0`) — restart
the node before retrying.

### Noise that is *not* a failure

A healthy session still logs plenty of these:

| Message | Note |
|---------|------|
| `Unsupported GPU detected!` / `device ID 11008 is not white-listed` | Thor is not on CloudXR 6.2's list; it streams regardless |
| `NvBitstreamParse Unsupported Video Codec 0` | logged once before codec negotiation |
| `nvstSetRemotePeerIceCandidate ... NVST_R_INVALID_STATE`, `nvstTraceClientBlobStats ...` | repeats every 5 s for the whole session |
| `No adapter found with the specified MAC`, `Address family 1 ... not supported` | `NvNetworkLinux` probing interfaces |
| `BandwidthEstimat ... Frame interval is HIGH!` | expected for a node that submits no frames |

The failure signatures worth grepping for are `Terminated unintentionally`,
`Failed to lock bitstream buffer` and `too high!`.

### Useful logs

| File (under `~/.cloudxr/logs/`) | Contains |
|---------------------------------|----------|
| `wss.*.log` | client connections and their source IPs |
| `cxr_server.*.log` | runtime settings banner, client/controller registration |
| `cxr_streamsdk.*.log` | encoder, codec and bitrate errors |
| `runtime_stderr.log` | why the runtime process itself failed to start (e.g. the missing Vulkan loader) |

The runtime is spawned with `env=os.environ.copy()`, so `NV_CXR_*` variables
exported before `ros2 run` reach it — e.g. `NV_CXR_EMPTY_FRAME_WIDTH` /
`NV_CXR_EMPTY_FRAME_HEIGHT` (default 512x512), used for apps that submit no
frames.

For full package details see
[`quest_pose_publisher/README.md`](../quest_pose_publisher/README.md).
