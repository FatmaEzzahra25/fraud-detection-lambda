package tn.p02.mr1;

import static org.junit.Assert.*;

import org.junit.Test;

public class TxParserTest {
    private static final String OK =
        "7,3,CASH_OUT,181.0,C840083671,181.0,0.0,C38997010,21182.0,0.0,1,0";

    @Test public void validLine() throws Exception {
        TxParser.Tx t = TxParser.parse(OK);
        assertEquals("C840083671", t.account);
        assertEquals(3, t.step);
        assertEquals(2, t.typeIdx);
        assertEquals(18100L, t.cents);
    }

    @Test public void headerDetected() {
        assertTrue(TxParser.isHeader("event_id,step,type,amount"));
        assertFalse(TxParser.isHeader(OK));
    }

    private static TxParser.Reject reject(String line) {
        try { TxParser.parse(line); fail("devait etre rejetee"); return null; }
        catch (TxParser.BadRecord e) { return e.reason; }
    }

    @Test public void rejects() {
        assertEquals(TxParser.Reject.WRONG_FIELD_COUNT, reject("1,1,PAYMENT,5.0,C1"));
        assertEquals(TxParser.Reject.BAD_STEP, reject("1,x,PAYMENT,5.0,C1,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.BAD_STEP, reject("1,0,PAYMENT,5.0,C1,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.BAD_AMOUNT, reject("1,1,PAYMENT,abc,C1,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.BAD_AMOUNT, reject("1,1,PAYMENT,NaN,C1,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.NEGATIVE_AMOUNT, reject("1,1,PAYMENT,-1,C1,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.EMPTY_ACCOUNT, reject("1,1,PAYMENT,5.0,,0,0,M1,0,0,0,0"));
        assertEquals(TxParser.Reject.UNKNOWN_TYPE, reject("1,1,FOO,5.0,C1,0,0,M1,0,0,0,0"));
    }

    @Test public void centsAreExact() throws Exception {
        long a = TxParser.parse("1,1,PAYMENT,0.10,C1,0,0,M1,0,0,0,0").cents;
        long b = TxParser.parse("2,1,PAYMENT,0.20,C1,0,0,M1,0,0,0,0").cents;
        assertEquals(30L, a + b);   // avec des double, 0.1 + 0.2 != 0.3
    }
}
