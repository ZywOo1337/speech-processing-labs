"""实验2.1：语音采集与读写。默认合成演示；--record 真人录音。"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.io import wavfile
from scipy.signal import resample_poly
from math import gcd

ROOT = Path(__file__).resolve().parent
RATE = 16000
CHUNK = 1024


def write_pcm(path: Path, samples: np.ndarray, rate: int) -> None:
    """16位、单声道、小端PCM；仅指定文件头采样率，不改变采样序列。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    samples = np.asarray(samples, dtype='<i2')
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(rate))
        wf.writeframes(samples.tobytes())


def read_pcm(path: Path) -> tuple[int, np.ndarray]:
    fs, samples = wavfile.read(path)  # 教程指定接口
    if samples.ndim != 1 or samples.dtype != np.int16:
        raise ValueError(f'{path}: 分析输入必须为16位单声道PCM。')
    if len(samples) == 0:
        raise ValueError(f'{path}: 音频为空。')
    return fs, samples


def normalize(samples: np.ndarray) -> np.ndarray:
    """先转换浮点再取绝对值，避免abs(int16(-32768))溢出；兼容静音。"""
    values = samples.astype(np.float64)
    peak = float(np.max(np.abs(values))) if values.size else 0.0
    return values / peak if peak > 0 else np.zeros_like(values)


def record(path: Path, seconds: float, device: int | None) -> None:
    import pyaudio
    pa = pyaudio.PyAudio()
    stream = None
    frames = []
    try:
        stream = pa.open(format=pyaudio.paInt16, channels=1, rate=RATE,
                         input=True, input_device_index=device,
                         frames_per_buffer=CHUNK, start=False)
        for n in (3, 2, 1):
            print(n, flush=True)
            time.sleep(1)
        print('开始录音，请朗读……', flush=True)
        stream.start_stream()
        remaining = round(RATE * seconds)
        while remaining:
            count = min(CHUNK, remaining)  # 最后一块按实际剩余帧数读取
            frames.append(stream.read(count, exception_on_overflow=True))
            remaining -= count
    finally:
        if stream is not None:
            if stream.is_active():
                stream.stop_stream()
            stream.close()
        pa.terminate()
    write_pcm(path, np.frombuffer(b''.join(frames), dtype='<i2'), RATE)
    print(f'录音已保存：{path}')


def play(path: Path, multiplier: float = 1.0, device: int | None = None) -> None:
    """wave.readframes读取数据，Stream.write播放；空bytes时退出。"""
    import pyaudio
    pa = pyaudio.PyAudio()
    stream = None
    try:
        with wave.open(str(path), 'rb') as wf:
            stream = pa.open(format=pa.get_format_from_width(wf.getsampwidth()),
                             channels=wf.getnchannels(),
                             rate=round(wf.getframerate() * multiplier),
                             output=True, output_device_index=device)
            while True:
                data = wf.readframes(CHUNK)
                if not data:
                    break
                stream.write(data)
    finally:
        if stream is not None:
            stream.stop_stream()
            stream.close()
        pa.terminate()


def import_audio(source: Path, target: Path) -> None:
    """外部文件转为16kHz/16bit/单声道；此处才使用真正的重采样。"""
    fs, x = wavfile.read(source)
    if x.dtype.kind == 'u':
        midpoint = float(2 ** (x.dtype.itemsize * 8 - 1))
        x = (x.astype(np.float64) - midpoint) / midpoint
    elif x.dtype.kind == 'i':
        x = x.astype(np.float64) / (2 ** (x.dtype.itemsize * 8 - 1))
    else:
        x = x.astype(np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    if not x.size or not np.isfinite(x).all():
        raise ValueError('外部音频为空或含非有限值。')
    if fs != RATE:
        divisor = gcd(int(fs), RATE)
        x = resample_poly(x, RATE // divisor, int(fs) // divisor)
    write_pcm(target, np.rint(np.clip(x, -1, 32767 / 32768) * 32768).astype('<i2'), RATE)


def synthesize(out: Path) -> tuple[Path, Path]:
    if sys.platform != 'win32':
        raise RuntimeError('合成演示使用Windows中文语音。其他系统请使用--input与--second-input。')
    config = {'output': str(out), 'items': [
        {'file': '_tts_main.wav', 'text': '你好，欢迎。'},
        {'file': '_tts_second.wav', 'text': '语音信号处理实验，采样让声音变成数字。'}]}
    config_path = out / '_tts_config.json'
    config_path.write_text(json.dumps(config, ensure_ascii=False), encoding='utf-8')
    try:
        subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                        '-File', str(ROOT / 'synthesize.ps1'), '-ConfigPath', str(config_path)],
                       check=True)
        targets = (out / 'C2_1_y_1.wav', out / 'C2_1_y_2_16000.wav')
        for item, target in zip(config['items'], targets):
            raw = out / item['file']
            fs, x = read_pcm(raw)
            if fs != RATE:
                raise ValueError('语音合成器未输出16000Hz。')
            # 增加首尾静音，主语音至少5秒；不裁切较长的自选语音。
            x = np.pad(x, (RATE // 2, RATE // 2))
            x = np.pad(x, (0, max(0, 5 * RATE - len(x))))
            write_pcm(target, x, RATE)
            raw.unlink()
        return targets
    finally:
        config_path.unlink(missing_ok=True)


def setup_plot() -> None:
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    plt.rcParams.update({'font.size': 11, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.dpi': 180})


def analyze(main: Path, second: Path, out: Path, source: str) -> dict:
    setup_plot()
    fs, x = read_pcm(main)
    if fs != RATE:
        raise ValueError('主录音必须为16000Hz。')
    t = np.arange(len(x)) / fs  # 按帧数构造时间轴，单位秒
    fig, ax = plt.subplots(figsize=(10, 3.3), layout='constrained')
    ax.plot(t, normalize(x), color='#167a92', linewidth=0.6)
    ax.set(title='“你好，欢迎”时域波形', xlabel='时间 / s', ylabel='归一化幅度',
           ylim=(-1.08, 1.08), xlim=(0, len(x) / fs))
    ax.grid(alpha=0.2)
    fig.savefig(out / 'waveform_main.png')
    plt.close(fig)

    # 实验要求3与思考题2：保持PCM序列不变，仅改变读出/文件头采样率。
    for rate in (32000, 8000):
        write_pcm(out / f'C2_1_y_1_{rate}.wav', x, rate)
    second_fs, y = read_pcm(second)
    if second_fs != RATE:
        raise ValueError('自选语音的原始采样率必须为16000Hz。')
    for rate in (32000, 8000):
        write_pcm(out / f'C2_1_y_2_{rate}.wav', y, rate)
    fig = plt.figure(figsize=(10, 8.0), layout='constrained')
    max_duration = len(y) / 8000
    for index, rate in enumerate((16000, 32000, 8000), start=1):
        ax = plt.subplot(3, 1, index)  # 教程指定plot与subplot
        plt.plot(np.arange(len(y)) / rate, normalize(y), color='#167a92', linewidth=0.5)
        plt.title(f'采样率 {rate} Hz | 样本数 {len(y)} | 时长 {len(y)/rate:.3f} s')
        plt.xlabel('时间 / s')
        plt.ylabel('归一化幅度')
        plt.xlim(0, max_duration)
        plt.ylim(-1.08, 1.08)
        ax.grid(alpha=0.2)
    fig.savefig(out / 'waveforms_three_rates.png')
    plt.close(fig)

    files = [main, out / 'C2_1_y_1_32000.wav', out / 'C2_1_y_1_8000.wav',
             second, out / 'C2_1_y_2_32000.wav', out / 'C2_1_y_2_8000.wav']
    rows = []
    for path in files:
        rate, samples = read_pcm(path)
        z = samples.astype(np.float64) / 32768
        with wave.open(str(path), 'rb') as wf:
            pcm_hash = hashlib.sha256(wf.readframes(wf.getnframes())).hexdigest()
            rows.append(dict(file=path.name, rate_hz=rate, channels=wf.getnchannels(),
                             bits=wf.getsampwidth()*8, samples=wf.getnframes(),
                             duration_s=len(samples)/rate, bytes=path.stat().st_size,
                             peak=float(np.max(np.abs(z))), rms=float(np.sqrt(np.mean(z*z))),
                             clipped_samples=int(np.sum((samples == -32768) | (samples == 32767))),
                             pcm_sha256=pcm_hash))
    result = {'source': source, 'normalization': 'x_float / max(abs(x_float)); silence -> zeros',
              'sample_rate_method': 'same PCM samples, changed WAV header rate; no resampling',
              'files': rows}
    (out / 'results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    with (out / 'results.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(f"{row['file']}: {row['rate_hz']} Hz, {row['samples']} frames, {row['duration_s']:.3f} s")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--record', action='store_true', help='麦克风真人录音')
    mode.add_argument('--input', type=Path, help='已有主语音WAV')
    mode.add_argument('--demo', action='store_true', help='Windows中文合成演示（默认）')
    parser.add_argument('--second-input', type=Path, help='已有自选语音WAV；须与--input同时使用')
    parser.add_argument('--seconds', type=float, default=5.0, help='每次录音秒数，默认5')
    parser.add_argument('--device', type=int, help='输入设备编号')
    parser.add_argument('--output-device', type=int, help='播放设备编号')
    parser.add_argument('--devices', action='store_true', help='列出设备后退出')
    parser.add_argument('--play', action='store_true', help='用数据流依次播放主语音1、2、0.5倍速')
    parser.add_argument('--out', type=Path, help='输出目录')
    args = parser.parse_args()
    if args.devices:
        import pyaudio
        pa = pyaudio.PyAudio()
        try:
            for i in range(pa.get_device_count()):
                d = pa.get_device_info_by_index(i)
                print(i, d['name'], 'input=', d['maxInputChannels'], 'output=', d['maxOutputChannels'])
        finally:
            pa.terminate()
        return
    if not 0 < args.seconds <= 300:
        parser.error('--seconds须大于0且不超过300。')
    if bool(args.input) != bool(args.second_input):
        parser.error('--input和--second-input须同时提供。')
    folder = '真人录音结果' if args.record else ('导入录音结果' if args.input else '演示结果')
    out = (args.out or ROOT / folder).resolve()
    out.mkdir(parents=True, exist_ok=True)
    first, second = out / 'C2_1_y_1.wav', out / 'C2_1_y_2_16000.wav'
    if args.record:
        input('第一段请说“你好，欢迎”。按回车后倒计时3秒：')
        record(first, args.seconds, args.device)
        input('第二段请说一段自选短句。按回车后倒计时3秒：')
        record(second, args.seconds, args.device)
        source = 'microphone: two recordings, 16000 Hz / 16 bit / mono'
    elif args.input:
        if args.input.resolve() == first or args.second_input.resolve() == second:
            parser.error('输入与输出文件须位于不同路径，避免覆盖原录音。')
        import_audio(args.input, first)
        import_audio(args.second_input, second)
        source = f'imported: {args.input.resolve()}; {args.second_input.resolve()}'
    else:
        first, second = synthesize(out)
        source = 'Windows System.Speech, Microsoft Huihui Desktop (zh-CN), rate=-1; synthetic demonstration, not microphone recording'
    analyze(first, second, out, source)
    if args.play:
        for multiplier in (1, 2, 0.5):
            print(f'播放主语音：{multiplier}倍速', flush=True)
            play(first, multiplier, args.output_device)
    print(f'全部处理完成：{out}')


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\n操作已中止。', file=sys.stderr)
        sys.exit(130)
    except Exception as exc:
        print(f'实验未完成：{exc}\n请检查依赖、音频设备或输入文件；不会自动伪造录音。', file=sys.stderr)
        sys.exit(1)
