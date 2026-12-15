import os

# The version is the release's tag, written into the image when it's built (RTLBOOK_VERSION, docker/Dockerfile): the
# tag's X.Y.Z in a release, git describe's (such as 0.18.3-2-gabc1234) in other builds, "dev" outside the image.
__version__ = os.environ.get("RTLBOOK_VERSION") or "dev"
