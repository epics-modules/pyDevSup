
import contextlib
import io
import os
import unittest
import tempfile
import time
import warnings

import numpy
from numpy.testing import assert_array_almost_equal, assert_array_equal

from ..db import getRecord
from .. import _dbapi
from .. import _init
from .. import ptable

from .util import IOCHelper

# short-circuit warning from base_registerRecordDeviceDriver()
os.environ['TOP'] = _dbapi.XPYDEV_BASE # external code use devsup.XPYDEV_BASE

class TestScan(IOCHelper):
    db = """
        record(longout, src) {
            field(OUT, "tgt PP")
        }
        record(longin, "tgt") {}
    """
    autostart = True

    def test_link(self):
        src, tgt = getRecord('src'), getRecord('tgt')

        with src:
            src.VAL = 42
            self.assertEqual(src.VAL, 42)

        with tgt:
            self.assertEqual(tgt.VAL, 0)

        self.assertEqual(src.scan(sync=True), 0) # lock and dbProcess() on this thread

        with tgt:
            self.assertEqual(tgt.VAL, 42)

class TestField(IOCHelper):
    db = """
        record(ai, "rec:ai") {
            field(VAL , "4.2")
            field(RVAL, "42")
        }
        record(stringin, "rec:si") {
            field(VAL, "")
        }
        record(waveform, "rec:wf:a") {
            field(FTVL, "DOUBLE")
            field(NELM, "10")
        }
        record(waveform, "rec:wf:l") {
            field(FTVL, "LONG")
            field(NELM, "10")
        }
        record(waveform, "rec:wf:s") {
            field(FTVL, "STRING")
            field(NELM, "10")
        }
        record(aai, "rec:aai:f") {
            field(FTVL, "DOUBLE")
            field(NELM, "10")
        }
        record(aai, "rec:aai:l") {
            field(FTVL, "LONG")
            field(NELM, "10")
        }
        record(aao, "src:aao:f") {
            field(FTVL, "DOUBLE")
            field(OUT,  "rec:aai:f PP")
            field(NELM, "10")
        }
        record(aao, "src:aao:l") {
            field(FTVL, "LONG")
            field(OUT,  "rec:aai:l PP")
            field(NELM, "10")
        }
    """

    def test_ai(self):
        rec = getRecord("rec:ai")

        with rec:
            self.assertEqual(rec.VAL, 4.2)
            self.assertEqual(rec.RVAL, 42)
            rec.VAL = 5.2
            rec.RVAL = 52
            self.assertEqual(rec.VAL, 5.2)
            self.assertEqual(rec.RVAL, 52)

            rec.VAL += 1.0
            self.assertEqual(rec.VAL, 6.2)

    def test_si(self):
        rec = getRecord("rec:si")

        with rec:
            self.assertEqual(rec.VAL, "")

            rec.VAL = "test"
            self.assertEqual(rec.VAL, "test")

            rec.VAL = ""
            self.assertEqual(rec.VAL, "")

            # implicitly truncates
            rec.VAL = "This is a really long string which should be truncated"
            self.assertEqual(rec.VAL, "This is a really long string which shou")

            # TODO: test unicode

    def array_float_test(self, src, tgt=None):
        with src:
            assert_array_almost_equal(src.VAL, [])
            if tgt is not None:
                assert_array_almost_equal(tgt.VAL, [])

            src.VAL = numpy.arange(5)
            assert_array_almost_equal(src.VAL, numpy.arange(5))
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_almost_equal(tgt.VAL, src.VAL)

            src.VAL = numpy.arange(10)
            assert_array_almost_equal(src.VAL, numpy.arange(10))
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_almost_equal(tgt.VAL, src.VAL)

            with self.assertRaises(ValueError):
                src.VAL = numpy.arange(15)

            src.VAL = []
            assert_array_almost_equal(src.VAL, [])
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_almost_equal(tgt.VAL, src.VAL)

            # in-place modification
            fld = src.field('VAL')
            fld.putarraylen(5)
            arr = fld.getarray()
            self.assertEqual(arr.shape, (10,)) # size of NELM
            arr[:5] = numpy.arange(5) # we only fill in the part in use
            arr[2] = 42.0

            assert_array_almost_equal(src.VAL, [0.0, 1.0, 42.0, 3.0, 4.0])
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_almost_equal(tgt.VAL, src.VAL)
            
    def array_long_test(self, src, tgt=None):
        with src:
            assert_array_equal(src.VAL, [])
            if tgt is not None:
                assert_array_equal(tgt.VAL, [])

            src.VAL = range(5)
            assert_array_equal(src.VAL, range(5))
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_equal(tgt.VAL, src.VAL)

            src.VAL = range(10)
            assert_array_equal(src.VAL, range(10))
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_equal(tgt.VAL, src.VAL)

            with self.assertRaises(ValueError):
                src.VAL = range(15)

            src.VAL = []
            assert_array_equal(src.VAL, [])
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_equal(tgt.VAL, src.VAL)

            # in-place modification
            fld = src.field('VAL')
            fld.putarraylen(5)
            arr = fld.getarray()
            self.assertEqual(arr.shape, (10,)) # size of NELM
            arr[:5] = range(5) # we only fill in the part in use
            arr[2] = 42

            assert_array_equal(src.VAL, [0, 1, 42, 3, 4])
            if tgt is not None:
                self.assertEqual(src.scan(sync=True), 0)
                assert_array_equal(tgt.VAL, src.VAL)

    def test_wf_float(self):
        rec = getRecord("rec:wf:a")
        self.array_float_test(rec)

    def test_wf_long(self):
        rec = getRecord("rec:wf:l")
        self.array_long_test(rec)
        
    def test_aai_float(self):
        rec = getRecord("rec:aai:f")
        self.array_float_test(rec)
        
    def test_aai_long(self):
        rec = getRecord("rec:aai:l")
        self.array_long_test(rec)
        
    def test_wf_string(self):
        rec = getRecord("rec:wf:s")

        with rec:
            assert_array_equal(rec.VAL, numpy.asarray([], dtype='S40'))

            rec.VAL = ["zero", "", "one", "This is a really long string which should be truncated", "", "last"]

            assert_array_equal(rec.VAL,
                                numpy.asarray(["zero", "", "one", "This is a really long string which shoul", "", "last"], dtype='S40'))
            
    def test_aao_long(self):
        tgt, src = getRecord('rec:aai:l'), getRecord('src:aao:l')
        self.array_long_test(src, tgt)

    def test_aao_float(self):
        tgt, src = getRecord('rec:aai:f'), getRecord('src:aao:f')
        self.array_float_test(src, tgt)

class TestDset(IOCHelper):
    db = """
        record(longin, "rec:li") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.test.test_db|TestDset foo bar")
        }
    """

    class Increment(object):
        def process(self, rec, reason):
            rec.VAL += 1
        def detach(self, rec):
            pass

    @classmethod
    def build(klass, rec, args):
        if rec.name()=='rec:li':
            return klass.Increment()
        else:
            raise RuntimeError("Unsupported")

    def test_increment(self):
        rec = getRecord('rec:li')

        with rec:
            self.assertEqual(rec.VAL, 0)
            self.assertEqual(rec.UDF, 1)

        self.assertEqual(rec.scan(sync=True), 0)

        with rec:
            self.assertEqual(rec.VAL, 1)
            self.assertEqual(rec.UDF, 0)
            
class TestAlarmScan(IOCHelper):
    db = """
    record(longin, "rec:inalarm:amsg") {
        field(PINI, "YES")
    }
    record(longin, "rec:inalarm:plain") {
        field(PINI, "YES")
    }
    record(longout, "rec:outalarm:amsg") {
        field(PINI, "YES")
        field(VAL,  "0")
    }
    record(longout, "rec:outalarm:plain") {
        field(PINI, "YES")
        field(VAL,  "0")
    }
    """
    def test_setin_severity_message(self):
        rec = getRecord("rec:inalarm:amsg")
        with rec:
            self.assertEqual(rec.SEVR, _dbapi.NO_ALARM)
            self.assertEqual(rec.STAT, _dbapi.NO_ALARM)
            if  _dbapi.epicsver[:4] >= (7, 0, 6, 0):
                self.assertEqual(rec.AMSG, "")
            self.assertEqual(rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.HIHI_ALARM, amsg="Meaningful input alarm message"), None)
            self.assertEqual(rec.scan(sync=True), 0)
            self.assertEqual(rec.STAT, _dbapi.HIHI_ALARM)
            if  _dbapi.epicsver[:4] >= (7, 0, 6, 0):
                self.assertEqual(rec.AMSG, "Meaningful input alarm message")
                
    def test_setin_severity_without_message(self):
        rec = getRecord("rec:inalarm:plain")
        with rec:
            self.assertEqual(rec.SEVR, _dbapi.NO_ALARM)
            self.assertEqual(rec.STAT, _dbapi.NO_ALARM)
            self.assertEqual(rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.COMM_ALARM), None)
            self.assertEqual(rec.scan(sync=True), 0)
            self.assertEqual(rec.SEVR, _dbapi.MAJOR_ALARM)
            self.assertEqual(rec.STAT, _dbapi.COMM_ALARM)

    def test_setout_severity_message(self):
        rec = getRecord("rec:outalarm:amsg")
        with rec:
            self.assertEqual(rec.SEVR, _dbapi.NO_ALARM)
            self.assertEqual(rec.STAT, _dbapi.NO_ALARM)
            if  _dbapi.epicsver[:4] >= (7, 0, 6, 0):
                self.assertEqual(rec.AMSG, "")
            self.assertEqual(rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.HIHI_ALARM, amsg="Meaningful output alarm message"), None)
            self.assertEqual(rec.scan(sync=True), 0)
            self.assertEqual(rec.STAT, _dbapi.HIHI_ALARM)
            if  _dbapi.epicsver[:4] >= (7, 0, 6, 0):
                self.assertEqual(rec.AMSG, "Meaningful output alarm message")
                
    def test_setout_severity_without_message(self):
        rec = getRecord("rec:outalarm:plain")
        with rec:
            self.assertEqual(rec.SEVR, _dbapi.NO_ALARM)
            self.assertEqual(rec.STAT, _dbapi.NO_ALARM)
            self.assertEqual(rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.COMM_ALARM), None)
            self.assertEqual(rec.scan(sync=True), 0)
            self.assertEqual(rec.SEVR, _dbapi.MAJOR_ALARM)
            self.assertEqual(rec.STAT, _dbapi.COMM_ALARM)

class TestLongStringField(IOCHelper):
    db = """
        record(lsi, "rec:lsi") {
            field(SIZV,  128)
            field(SCAN,  "I/O Intr")
        }
        record(lso, "rec:lso") {
            field(SIZV,  128)
            field(DOL,   "rec:lsi.VAL$")
            field(OMSL,  "closed_loop")
        }
    """
    if  _dbapi.epicsver[:4] < (3, 15, 0, 2):
        # Long strings not impletemented yet.
        db = None

    def test_lsilso(self):
        if  _dbapi.epicsver[:4] < (3, 15, 0, 2):
            # Long strings not impletemented yet.
            return
 
        lsi = getRecord("rec:lsi")
        lso = getRecord("rec:lso")

        with lsi:
            self.assertEqual(lsi.VAL, "")

            lsi.VAL = "test"
            self.assertEqual(lsi.VAL, "test")

            lsi.VAL = ""
            self.assertEqual(lsi.VAL, "")

            # does not truncate
            lsi.VAL = "This is a really long string which should NOT be truncated"
            self.assertEqual(lsi.VAL, "This is a really long string which should NOT be truncated")
        
        self.assertEqual(lso.scan(sync=True), 0)
        time.sleep(0.01) # The linked value needs a small amount of time to update.

        with lso:
            self.assertEqual(lso.VAL, lsi.VAL)
            
class TestInt64Field(IOCHelper):
    db = """
        record(int64in, "rec:in64") {
            field(SCAN,  "I/O Intr")
        }
        record(int64out, "rec:out64") {
            field(DOL,   "rec:in64.VAL")
            field(OMSL,  "closed_loop")
        }
    """
    if  _dbapi.epicsver[:4] < (3, 16, 1, 0):
        # Long ints not implemented yet.
        db = None

    def testint64(self):
        if  _dbapi.epicsver[:4] < (3, 16, 1, 0):
            # Long ints not implemented yet.
            return
        in64 = getRecord("rec:in64")
        out64 = getRecord("rec:out64")

        with in64:
            self.assertEqual(in64.VAL, 0)

            in64.VAL = 42
            self.assertEqual(in64.VAL, 42)

            in64.VAL = 0x7FFFFFFFFFFFFFFE
            self.assertEqual(in64.VAL, 0x7FFFFFFFFFFFFFFE)

            in64.VAL = 0x7FFFFFFFFFFFFFFF
            self.assertEqual(in64.VAL, 0x7FFFFFFFFFFFFFFF)
        
        self.assertEqual(out64.scan(sync=True), 0)
        time.sleep(0.01) # The linked value needs a small amount of time to update.

        with out64:
            self.assertEqual(out64.VAL, in64.VAL)

class TestCalcOutRecord(IOCHelper):
    db = """
        record(calcout, "rec:calcout") {
            field(OOPT, "On Change")
            field(INPA, "0")
            field(INPB, "0")
            field(CALC, "A+B")
        }
    """
    def test_calcoutrecord(self):
        rec = getRecord('rec:calcout')
        self.assertEqual(rec.VAL, 0)
        rec.A = 40
        rec.B = 2
        self.assertEqual(rec.scan(sync=True), 0)
        self.assertEqual(rec.VAL, 42)
   


class TestAlarm(IOCHelper):
    db = """
        record(longin, "rec:alarm:msg") {}
        record(longin, "rec:alarm:plain") {}
    """

    def test_set_severity_message(self):
        rec = getRecord("rec:alarm:msg")

        with rec:
            rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.HIHI_ALARM, amsg="Meaningful alarm message")
            self.assertEqual(rec.NSEV, _dbapi.MAJOR_ALARM)
            self.assertEqual(rec.NSTA, _dbapi.HIHI_ALARM)
            if  _dbapi.epicsver[:4] >= (7, 0, 6, 0):
                self.assertEqual(rec.NAMSG, "Meaningful alarm message")

    def test_set_severity_without_message(self):
        rec = getRecord("rec:alarm:plain")

        with rec:
            rec.setSevr(_dbapi.MAJOR_ALARM, _dbapi.COMM_ALARM)
            self.assertEqual(rec.NSEV, _dbapi.MAJOR_ALARM)
            self.assertEqual(rec.NSTA, _dbapi.COMM_ALARM)

class TestPTableUDF(IOCHelper):
    """UDF handling of ptable device support.

    longin and bi with VAL written directly skip the record support
    code which clears UDF, so ptable clears it after a successful read.
    """
    db = """
        record(longin, "ptudf:li") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.ptable ptudf get A")
        }
        record(bi, "ptudf:bi") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.ptable ptudf get A")
        }
        record(longin, "ptudf:none") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.ptable ptudf get N")
        }
        record(longin, "ptudf:bad") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.ptable ptudf get BAD")
        }
        record(longout, "ptudf:lo") {
            field(DTYP, "Python Device")
            field(OUT , "@devsup.ptable ptudf set O")
        }
    """

    class Table(ptable.TableBase):
        A = ptable.Parameter()
        N = ptable.Parameter()    # never set, stays None
        BAD = ptable.Parameter()
        O = ptable.Parameter()

    def setUp(self):
        # The table must exist before iocInit() attaches records to it.
        self.table = self.Table(name='ptudf')
        self.addCleanup(ptable._tables.pop, 'ptudf', None)
        self.table.A.value = 1
        self.table.BAD.value = 'not a number'
        super(TestPTableUDF, self).setUp()

    def assertUDF(self, name, udf, sevr, stat=None):
        rec = getRecord(name)
        with rec:
            self.assertEqual(rec.UDF, udf)
            self.assertEqual(rec.SEVR, sevr)
            if stat is not None:
                self.assertEqual(rec.STAT, stat)

    def test_input_clears_udf(self):
        for name in ('ptudf:li', 'ptudf:bi'):
            self.assertUDF(name, 1, _dbapi.INVALID_ALARM, _dbapi.UDF_ALARM)
            getRecord(name).scan(sync=True)
            self.assertUDF(name, 0, _dbapi.NO_ALARM, _dbapi.NO_ALARM)
            with getRecord(name) as rec:
                self.assertEqual(rec.VAL, 1)

    def test_none_value_stays_udf(self):
        self.assertEqual(getRecord('ptudf:none').scan(sync=True), 2)
        self.assertUDF('ptudf:none', 1, _dbapi.INVALID_ALARM, _dbapi.UDF_ALARM)

    def test_failed_write_stays_udf(self):
        # Writing a str to a longin raises, so UDF must not be cleared.
        # The exception is expected: capture the traceback so it isn't
        # printed in the test output, and check that it was reported.
        BAD = getRecord('ptudf:bad')
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(BAD.scan(sync=True), 2)
            self.assertIn('TypeError', err.getvalue())
        self.assertUDF('ptudf:bad', 1, _dbapi.INVALID_ALARM, _dbapi.READ_ALARM)
        
        # Now we write a valid numeric value.
        # This causes UDF to be cleared.
        self.table.BAD.value = 1
        self.assertEqual(BAD.scan(sync=True), 2)
        self.assertEqual(BAD.VAL, 1)
        
        # Now we write an invalid string value again.
        # This does not cause UDF to be reset, but does raise an alarm.
        self.table.BAD.value = 'also not a number'
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(BAD.scan(sync=True), 2)
            self.assertIn('TypeError', err.getvalue())
        self.assertUDF('ptudf:bad', 0, _dbapi.INVALID_ALARM, _dbapi.READ_ALARM)

    def test_output_never_set_stays_udf(self):
        # Processing an output record whose VAL was never set must not
        # clear UDF, however many times it is processed.
        for _ in range(2):
            self.assertEqual(getRecord('ptudf:lo').scan(sync=True), 0)
            self.assertUDF('ptudf:lo', 1, _dbapi.INVALID_ALARM, _dbapi.UDF_ALARM)

class TestRawDeprecated(IOCHelper):
    """'raw' is the deprecated name for the 'not_raw' attribute"""
    db = """
        record(bi, "raw:bi") {
            field(DTYP, "Python Device")
            field(INP , "@devsup.test.test_db|TestRawDeprecated")
        }
    """
    autostart = False

    class RawSupport(object):
        raw = True  # deprecated spelling of not_raw = True
        def process(self, rec, reason):
            rec.VAL = 1
        def detach(self, rec):
            pass

    @classmethod
    def build(klass, rec, args):
        return klass.RawSupport()

    def test_raw(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            self.iocInit()
        self.assertTrue(any(issubclass(w.category, FutureWarning)
                            and "'raw'" in str(w.message) for w in caught))

        rec = getRecord('raw:bi')
        self.assertEqual(rec.scan(sync=True), 0)
        with rec:
            # Still treated as not_raw: the VAL written by process() is
            # not overwritten by converting RVAL (0).
            self.assertEqual(rec.VAL, 1)
