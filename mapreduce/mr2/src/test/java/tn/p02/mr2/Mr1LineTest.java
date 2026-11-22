package tn.p02.mr2;

import static org.junit.Assert.*;

import org.junit.Test;

public class Mr1LineTest {
    @Test public void validLine() throws Exception {
        Mr1Line.Parsed p = Mr1Line.parse("C_B,3,3,1016.00,338.6667,1000.00,0,0,0,2,1");
        assertEquals("C_B", p.entity);
        assertEquals(3, p.row.step);
        assertEquals(3, p.row.n);
        assertEquals(101600, p.row.sumCents);
        assertEquals(100000, p.row.maxCents);
        assertEquals(0, p.row.ntc);
        Mr1Line.Parsed q = Mr1Line.parse("C_C,5,2,10000.00,5000.0000,5000.00,0,1,1,0,0");
        assertEquals(2, q.row.ntc);   // TRANSFER + CASH_OUT
    }

    private static Mr1Line.Reject reject(String l) {
        try { Mr1Line.parse(l); fail(); return null; } catch (Mr1Line.BadLine e) { return e.reason; }
    }

    @Test public void rejects() {
        assertEquals(Mr1Line.Reject.WRONG_FIELD_COUNT, reject("A,1,2,3"));
        assertEquals(Mr1Line.Reject.BAD_STEP, reject("A,x,1,5.00,5.0000,5.00,0,0,0,0,0"));
        assertEquals(Mr1Line.Reject.BAD_NUMBER, reject("A,1,1,abc,5.0000,5.00,0,0,0,0,0"));
        assertEquals(Mr1Line.Reject.EMPTY_ENTITY, reject(",1,1,5.00,5.0000,5.00,0,0,0,0,0"));
        assertEquals(Mr1Line.Reject.NEGATIVE_VALUE, reject("A,1,0,5.00,5.0000,5.00,0,0,0,0,0"));
    }
}
