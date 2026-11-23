import shutil


def ffmpeg_exe():
    """ffmpeg from the system, or the copy that the imageio-ffmpeg package ships (used on the Mac)."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise RuntimeError("ffmpeg not found. Run setup.command again.")
