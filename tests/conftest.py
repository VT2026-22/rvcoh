"""Shared ELF fixtures: initialize memory before System snapshots it for Checker."""

from dataclasses import replace

import pytest


@pytest.fixture
def image_with_word():
    def initialize(image, address, value):
        segments = []
        for segment in image.segments:
            if segment.address <= address < segment.end_address:
                data = bytearray(segment.data.ljust(segment.memory_size, b"\0"))
                offset = address - segment.address
                data[offset : offset + 4] = value.to_bytes(4, "little")
                segment = replace(segment, data=bytes(data))
            segments.append(segment)
        return replace(image, segments=tuple(segments))

    return initialize
