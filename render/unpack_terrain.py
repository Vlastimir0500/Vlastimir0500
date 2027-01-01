"""Lossless terrain height field: byte planes of differenced float bit patterns."""
import lzma
import sys

import numpy as np

r = np.frombuffer(lzma.decompress(open(sys.argv[1], "rb").read()), "u1").reshape(3, 4, -1).transpose(0, 2, 1).copy().view("<u4").reshape(3, 2300, 2000).transpose(1, 2, 0)
np.save(sys.argv[2], np.cumsum(r.astype(np.int64), axis=1).astype("<u4").copy(order="C").view("<f4"))
