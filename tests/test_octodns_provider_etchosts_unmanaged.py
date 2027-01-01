#
#
#

from os.path import join
from tempfile import TemporaryDirectory
from unittest import TestCase

from helpers import UNMANAGED, with_managed_by, without_managed_by

from octodns.record import Record
from octodns.zone import Zone

from octodns_etchosts import EtcHostsProvider


class TestEtcHostsProviderUnmanaged(TestCase):
    def _zone(self, name, records):
        zone = Zone(name, [])
        for name, _type, value, octodns in records:
            data = {
                'type': _type,
                'ttl': 60,
                'value': value,
                'octodns': octodns,
            }
            zone.add_record(Record.new(zone, name, data))
        return zone

    def _hosts(self, *zones):
        # returns the contents of the last zone's file, without its header
        with TemporaryDirectory() as directory:
            provider = EtcHostsProvider('test', directory)
            plans = [provider.plan(z) for z in zones]
            for plan in plans:
                provider.apply(plan)
            with open(join(directory, f'{zones[-1].name}hosts')) as fh:
                return fh.read().split('\n\n', 1)[1]

    @with_managed_by()
    def test_not_written(self):
        for octodns in UNMANAGED:
            with self.subTest(octodns=octodns):
                zone = self._zone(
                    'unit.tests.',
                    (
                        ('*.wild', 'A', '1.1.1.1', octodns),
                        ('a', 'A', '2.2.2.2', octodns),
                        # not hidden by the unmanaged A
                        ('a', 'AAAA', '::2', {}),
                        ('b', 'A', '3.3.3.3', {'included': ['test']}),
                        ('c', 'CNAME', 'b.unit.tests.', octodns),
                    ),
                )
                self.assertEqual(
                    '::2\ta.unit.tests\n\n3.3.3.3\tb.unit.tests\n\n',
                    self._hosts(zone),
                )

    @with_managed_by()
    def test_resolved_through(self):
        for octodns in UNMANAGED:
            with self.subTest(octodns=octodns):
                other = self._zone(
                    'other.tests.',
                    (
                        ('*.wild', 'A', '1.1.1.1', octodns),
                        ('a', 'A', '2.2.2.2', octodns),
                        ('b', 'A', '3.3.3.3', {}),
                        ('hop', 'CNAME', 'b.other.tests.', octodns),
                        ('gone', 'CNAME', 'nope.other.tests.', octodns),
                    ),
                )
                zone = self._zone(
                    'unit.tests.',
                    (
                        ('1', 'CNAME', 'a.other.tests.', {}),
                        ('2', 'CNAME', 'hop.other.tests.', {}),
                        ('3', 'CNAME', 'x.wild.other.tests.', {}),
                        ('4', 'CNAME', 'gone.other.tests.', {}),
                    ),
                )
                self.assertEqual(
                    '''# 1.unit.tests. -> a.other.tests.
# ** a.other.tests. is unmanaged **
2.2.2.2\t1.unit.tests

# 2.unit.tests. -> hop.other.tests.
# hop.other.tests. -> b.other.tests.
# ** hop.other.tests. is unmanaged **
3.3.3.3\t2.unit.tests

# 3.unit.tests. -> x.wild.other.tests.
# ** *.wild.other.tests. is unmanaged **
# *.wild.other.tests.
1.1.1.1\t3.unit.tests

# 4.unit.tests. -> gone.other.tests.
# gone.other.tests. -> nope.other.tests.
# ** gone.other.tests. is unmanaged **
# ** unavailable **

''',
                    self._hosts(other, zone),
                )

    @without_managed_by()
    def test_old_octodns(self):
        for octodns in UNMANAGED:
            with self.subTest(octodns=octodns):
                zone = self._zone(
                    'unit.tests.',
                    (
                        ('a', 'A', '2.2.2.2', octodns),
                        ('b', 'CNAME', 'a.unit.tests.', {}),
                    ),
                )
                self.assertEqual(
                    '''2.2.2.2\ta.unit.tests

# b.unit.tests. -> a.unit.tests.
2.2.2.2\tb.unit.tests

''',
                    self._hosts(zone),
                )
