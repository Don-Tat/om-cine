import unittest
import io
import struct
from fractions import Fraction
from packet_audit import timing, movie_parameters


def box(kind,data):
    return struct.pack('>I4s',8+len(data),kind)+data


class PacketTests(unittest.TestCase):
    def test_private_movie_fields(self):
        tag = bytearray(523)
        struct.pack_into('>4sI4s',tag,0,b'OMDS',519,b'prms')
        tag[282],tag[520] = 3,14
        struct.pack_into('>hhh',tag,431,-2,-2,1)
        def parse(data,count=1):
            tags = box(b'TAGS',bytes(16)+data)*count
            return movie_parameters(io.BytesIO(box(b'moov',box(b'udta',tags))))
        self.assertEqual(parse(tag),dict(mode_code=3,codec_code=14,filter_fields=[-2,-2,1],
                                         capture_rate_override_fps=None))
        struct.pack_into('>H',tag,521,5000)
        self.assertEqual(parse(tag)['capture_rate_override_fps'],50)
        for code, name in [(21,'OM-Cinema2'),(20,'OM-Cinema1'),(16,'OM-Log400')]:
            tag[282] = code
            self.assertEqual(parse(tag)['movie_look'],name)
        self.assertIsNone(movie_parameters(io.BytesIO(box(b'mdat',tag))))
        with self.assertRaisesRegex(ValueError,'Truncated'):
            parse(tag[:-1])
        with self.assertRaisesRegex(ValueError,'Ambiguous'):
            parse(tag,2)
        tag[7] += 1
        self.assertIsNone(parse(tag))

    def test_reordering(self):
        result = timing([(500,100),(2500,100),(1500,100)],24,Fraction(1,24000))
        self.assertEqual(result['irregular_indices'],[])
        self.assertEqual(result['seconds'],0.125)

    def test_duplicate_and_gap(self):
        for end in (1000,3000):
            result = timing([(0,1),(1000,1),(end,1)],24,Fraction(1,24000))
            self.assertEqual(result['irregular_indices'],[2])
