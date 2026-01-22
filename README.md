# Disko - WLED Audio Server for macOS

Real-time audio reactive sync server for WLED devices on macOS. Captures system audio via BlackHole, performs FFT analysis, and transmits UDP packets to WLED devices for synchronized audio-reactive lighting effects.

## Features

- 🎵 Real-time audio capture from system audio
- 📊 FFT-based frequency analysis with 16-band bucketing
- 🎚️ Auto-gain control for optimal LED response
- 🥁 Beat detection in bass frequencies
- 📡 UDP broadcast/multicast/targeted transmission
- 🔧 Configurable processing pipeline
- 🍎 Native macOS support via BlackHole

## Requirements

- **macOS**: 10.15+ (Catalina or later)
- **Python**: 3.9 or higher
- **BlackHole**: Virtual audio driver for system audio capture

## Installation

### 1. Install System Dependencies

```bash
# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install BlackHole virtual audio driver
brew install blackhole-2ch
```

### 2. Configure Audio Routing

1. Open **Audio MIDI Setup** (Applications → Utilities → Audio MIDI Setup)
2. Click the **+** button at the bottom-left
3. Select **"Create Multi-Output Device"**
4. Check both:
   - Your speakers/headphones
   - BlackHole 2ch
5. Right-click the Multi-Output Device → **"Use This Device For Sound Output"**

### 3. Install Python Dependencies

```bash
# Clone or download this repository
cd disko

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

```bash
# Activate virtual environment
source venv/bin/activate

# Run the server
python main.py
```

The server will:

1. Capture audio from BlackHole device
2. Process through FFT and bucketing
3. Broadcast UDP packets to WLED devices on port 11988

Press `Ctrl+C` to stop.

## Configuration

Edit the configuration in [main.py](main.py) or create a `config.py`:

```python
config = {
    'device_name': 'BlackHole 2ch',    # Audio input device
    'sample_rate': 44100,               # Sample rate (Hz)
    'blocksize': 2048,                  # Block size (power of 2)
    'channels': 2,                      # Stereo input
    'silence_threshold': 0.001,         # -60dB noise floor
    'min_freq': 40.0,                   # Minimum frequency (Hz)
    'max_freq': 10000.0,                # Maximum frequency (Hz)
    'distribution': 'logarithmic',      # Bucket distribution
    'scaling': 'sqrt',                  # Value scaling mode
    'auto_gain': True,                  # Auto gain control
    'send_mode': 'BROADCAST_LAN',       # Network mode
    'sr_port': 11988,                   # WLED sound reactive port
    'target_ips': []                    # Specific IPs (if TARGET_LIST mode)
}
```

### Send Modes

- **BROADCAST_LAN**: Broadcasts to all devices on local network (default)
- **MULTICAST**: Sends to multicast group (239.0.0.1)
- **TARGET_LIST**: Sends to specific IP addresses in `target_ips`

## WLED Setup

1. Install **WLED Sound Reactive** (SR) version on your ESP32 device
2. Enable **Audio Reactive** in WLED settings
3. Set sync mode to **"Receive"**
4. Ensure WLED device is on the same network as your Mac

## Project Structure

```
disko/
├── main.py                    # Main application entry point
├── audio_capture.py           # Audio device interface (sounddevice)
├── audio_processor.py         # Base classes for processing pipeline
├── config.py                  # Configuration management
├── network_manager.py         # UDP transmission
├── wled_packet.py             # WLED Audio Sync Protocol v2
├── processors/                # Processing pipeline modules
│   ├── __init__.py
│   ├── silence_detector.py    # Silence detection
│   ├── statistics.py          # Zero-crossing, amplitude stats
│   ├── fft_transform.py       # FFT with windowing
│   ├── bucketizer.py          # 16-band frequency bucketing
│   ├── gain_control.py        # Auto-gain normalization
│   └── beat_detector.py       # Bass energy beat detection
├── requirements.txt           # Python dependencies
├── pyproject.toml            # Project metadata
└── README.md                 # This file
```

## Architecture

The application uses a **multi-threaded architecture**:

```
Audio Capture Thread  →  Queue  →  Processing Thread  →  Network Manager
                                          ↓
                                   Processor Chain:
                                   1. Silence Detector
                                   2. Statistics
                                   3. FFT Transform
                                   4. Beat Detector
                                   5. Bucketizer
                                   6. Auto Gain Control
```

## Troubleshooting

### "Audio device not found"

- Verify BlackHole is installed: `brew list | grep blackhole`
- List devices: `python -c "from audio_capture import AudioCapture; AudioCapture.list_devices()"`
- Check device name matches exactly (case-sensitive)

### "No audio captured"

- Ensure Multi-Output Device is set as system output
- Play audio and verify it's audible
- Check macOS microphone permissions: System Preferences → Security & Privacy → Privacy → Microphone
- Increase `silence_threshold` if audio is very quiet

### WLED devices not responding

- Verify WLED is Sound Reactive version
- Enable Audio Reactive in WLED settings
- Set WLED sync mode to "Receive"
- Check devices are on same network
- Try `TARGET_LIST` mode with specific IP

### High CPU usage

- Increase `blocksize` (e.g., 4096)
- Use `linear` distribution instead of `logarithmic`
- Lower `max_freq` (e.g., 5000)

## Performance

Expected performance on M1 MacBook Air:

- **CPU Usage**: 1-3%
- **Memory**: 40-60 MB
- **Latency**: 20-50ms
- **Bandwidth**: ~20 Kbps

## macOS Permissions

On first run, macOS will prompt:

> "Python would like to access the microphone"

Click **"OK"** to allow (required even for loopback audio).

If denied, enable manually:

- System Preferences → Security & Privacy → Privacy → Microphone
- Check the box next to Terminal or Python

## Development

### Running Tests

List available audio devices:

```bash
python audio_capture.py
```

Test individual processors:

```bash
python processors/fft_transform.py
```

### Adding Custom Processors

Create a new processor by extending `AudioProcessor`:

```python
from audio_processor import AudioProcessor, AudioData

class MyProcessor(AudioProcessor):
    def _process(self, data: AudioData) -> AudioData:
        # Your processing logic here
        return data
```

Add to chain in [main.py](main.py):

```python
chain.add_processor(MyProcessor())
```

## License

See LICENSE file for details.

## Credits

Based on the SR-WLED Audio Server specification for Windows, adapted for macOS with Python.

## Resources

- **BlackHole**: https://github.com/ExistentialAudio/BlackHole
- **WLED Audio Sync**: https://mm.kno.wled.ge/WLEDSR/UDP-Sound-Sync
- **sounddevice**: https://python-sounddevice.readthedocs.io/

## Support

For issues, questions, or contributions, please open an issue on GitHub.

---

**Made with ♥ for the WLED community**
