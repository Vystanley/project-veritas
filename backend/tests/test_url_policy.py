"""The backend only accepts links to supported video sites."""

import pytest
from pydantic import ValidationError

from models import FactCheckRequest


@pytest.mark.parametrize("url", [
    "https://www.tiktok.com/@user/video/7456898678138146080",
    "https://vm.tiktok.com/ZMabc123/",
    "https://youtu.be/dQw4w9WgXcQ",
    "http://m.facebook.com/watch/?v=1",
    "https://x.com/user/status/1",
    "  https://www.instagram.com/reel/abc/  ",
])
def test_supported_links_pass(url):
    assert FactCheckRequest(video_url=url).video_url == url.strip()


@pytest.mark.parametrize("url", [
    "--exec=touch /tmp/pwned",            # option injection into yt-dlp
    "--version",
    "http://169.254.169.254/latest/meta-data/",  # cloud metadata (SSRF)
    "http://localhost:8001/api/health",
    "file:///etc/passwd",
    "https://netflix.com/watch/1",        # "x.com" only as a whole label
    "https://tiktok.com.evil.example/v",
    "https://evil.example/?u=https://tiktok.com/v",
    "https://user:pw@www.tiktok.com/v",
    "https://www.tiktok.com:8443/v",
    "https://www.tiktok.com/v\nX-Injected: 1",
    "tiktok.com/@user/video/1",           # no scheme
    "https://www.tiktok.com/" + "a" * 3000,
])
def test_everything_else_is_rejected(url):
    with pytest.raises(ValidationError):
        FactCheckRequest(video_url=url)
