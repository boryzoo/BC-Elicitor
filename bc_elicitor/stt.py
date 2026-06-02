import os
from pathlib import Path

def transcribe(audio_path: str, output_path: str, device: str = "auto") -> str:
    """
    Transcribes audio using ModelScope FunASR + Cam++ Speaker Diarization.
    Outputs speaker-separated text with timestamps.
    
    Output line format:
        [说话者 0] (12.34s - 18.50s): 你看冰菓那段……
    """
    audio_filepath = Path(audio_path)
    output_filepath = Path(output_path)

    if not audio_filepath.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    # Set Models Cache local environment variable to prevent polluting global dirs
    os.environ["MODELSCOPE_CACHE"] = str(Path(audio_path).parent / "model_cache")

    print(f"Loading FunASR models on device: {device}...")
    from funasr import AutoModel

    # Map device parameter
    target_device = device
    if device == "auto":
        # In Mac environment, check if hardware acceleration (mps) is available
        import sys
        if sys.platform == "darwin":
            target_device = "mps"
        else:
            target_device = "cpu"

    # Initialize model with configurations from run_funasr.py
    model = AutoModel(
        model="paraformer-zh",  
        vad_model="fsmn-vad",
        punc_model="ct-punc",
        spk_model="cam++", 
        device=target_device, 
        disable_update=True
    )

    print(f"Transcribing audio file: {audio_path}")
    # inference batch size 300s (5 mins) is suitable for 16GB Macs
    res = model.generate(input=str(audio_filepath), batch_size_s=300)

    lines = []
    for item in res:
        sentence_info = item.get("sentence_info", [])
        if sentence_info:
            for sent in sentence_info:
                spk = sent.get('spk', 0)
                # Convert timestamps to float seconds (incoming is milliseconds)
                start_sec = sent.get('start', 0) / 1000.0
                end_sec = sent.get('end', 0) / 1000.0
                sent_text = sent.get('text', '').strip()
                lines.append(f"[说话者 {spk}] ({start_sec:.2f}s - {end_sec:.2f}s): {sent_text}")
        else:
            # Fallback to full text if speaker info is missing
            full_text = item.get("text", "").strip()
            lines.append(f"[说话者 0] (0.00s - 0.00s): {full_text}")

    # Write output file
    output_filepath.parent.mkdir(parents=True, exist_ok=True)
    output_filepath.write_text("\n".join(lines), encoding="utf-8")
    print(f"Successfully transcribed audio and wrote output to: {output_path}")

    return str(output_filepath)
