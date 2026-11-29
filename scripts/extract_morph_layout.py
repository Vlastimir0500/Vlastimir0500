"""Derive compact top-cell routing-density textures from the pinned CI submission.

Download tt_submission from MORPH run 44727701671. Pass its ZIP to this script.
The profile renderer uses the committed reduction and needs no artifact access.
"""
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile
import zlib


DATA = Path(__file__).resolve().parent / "project_data"
GDS_SHA256 = "a85915640317aead01dbcda21f2c18d78eb1dd15183448c4cbfebee5ca0581dd"
CELL = "tt_um_rattandeep_morph_v2"
WIDTH, HEIGHT = 400, 165
BOUNDARY = (1724160, 710640)
LAYERS = (8, 10, 30, 50)


def rectangles(data):
    """Read Manhattan rectangles and two-point wires directly on the selected cell."""
    offset = 0
    cell = ""
    element = None
    while offset < len(data):
        length, record, _ = struct.unpack_from(">HBB", data, offset)
        if length < 4 or length % 2 or offset + length > len(data):
            raise ValueError("Invalid GDS record")
        payload = data[offset + 4:offset + length]
        offset += length
        if record == 6:
            cell = payload.rstrip(b"\0").decode()
        if cell != CELL:
            continue
        if record in (8, 9):
            element, end_type, width = record, 0, 0
            begin_extension = end_extension = 0
        elif record == 17:
            element = None
        elif element and record in (13, 14, 15, 33, 48, 49):
            value = int.from_bytes(payload, "big", signed=True)
            if record == 13:
                layer = value
            elif record == 14:
                datatype = value
            elif record == 15:
                width = abs(value)
            elif record == 33:
                end_type = value
            elif record == 48:
                begin_extension = value
            else:
                end_extension = value
        elif element and record == 16 and datatype == 0 and layer in LAYERS:
            points = list(struct.iter_unpack(">ii", payload))
            xs, ys = zip(*points)
            x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
            if element == 9:
                if len(points) != 2 or (x0 != x1 and y0 != y1):
                    raise ValueError("Unexpected non-Manhattan wire")
                half = width / 2
                if end_type == 2:
                    begin_extension = end_extension = half
                if end_type not in (0, 2, 4):
                    raise ValueError("Unsupported GDS path ends")
                if x0 == x1:
                    if ys[0] > ys[1]:
                        begin_extension, end_extension = end_extension, begin_extension
                    x0, x1, y0, y1 = x0-half, x1+half, y0-begin_extension, y1+end_extension
                else:
                    if xs[0] > xs[1]:
                        begin_extension, end_extension = end_extension, begin_extension
                    x0, x1, y0, y1 = x0-begin_extension, x1+end_extension, y0-half, y1+half
            elif len(points) != 5 or len(set(xs)) != 2 or len(set(ys)) != 2:
                raise ValueError("Unexpected non-rectangular boundary")
            yield layer, (x0, y0, x1, y1)


def extract(zip_path):
    with zipfile.ZipFile(zip_path) as archive:
        data = archive.read("tt_submission/" + CELL + ".gds")
        if hashlib.sha256(data).hexdigest() != GDS_SHA256:
            raise ValueError("Expected the GDS from MORPH run 44727701671")
        origin = json.loads(archive.read("tt_submission/commit_id.json"))
        license_text = archive.read("LICENSE")
    grids = {layer: [0.] * (WIDTH * HEIGHT) for layer in LAYERS}
    counts = dict.fromkeys(LAYERS, 0)
    for layer, (left, bottom, right, top) in rectangles(data):
        counts[layer] += 1
        x0, x1 = left * WIDTH / BOUNDARY[0], right * WIDTH / BOUNDARY[0]
        y0, y1 = HEIGHT - top * HEIGHT / BOUNDARY[1], HEIGHT - bottom * HEIGHT / BOUNDARY[1]
        for row in range(max(0, math.floor(y0)), min(HEIGHT, math.ceil(y1))):
            overlap_y = min(row+1,y1) - max(row,y0)
            for col in range(max(0, math.floor(x0)), min(WIDTH, math.ceil(x1))):
                grids[layer][row*WIDTH+col] += overlap_y * (min(col+1,x1)-max(col,x0))
    result = dict(origin=origin, gds_sha256=GDS_SHA256, cell=CELL, width=WIDTH,
                  height=HEIGHT, boundary_dbu=BOUNDARY, rectangles=counts, planes={})
    for layer, grid in grids.items():
        density = bytes(round(255 * min(1., v)) for v in grid)
        result["planes"][str(layer)] = base64.b64encode(zlib.compress(density, 9)).decode()
    DATA.mkdir(exist_ok=True)
    (DATA / "morph-layout.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    (DATA / "MORPH-LICENSE.txt").write_bytes(license_text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission_zip", type=Path)
    extract(parser.parse_args().submission_zip)
