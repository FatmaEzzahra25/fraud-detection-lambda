package tn.p02.mr1;

import static org.junit.Assert.*;

import java.io.*;

import org.junit.Test;

public class StatsWritableTest {
    private static StatsWritable one(String amount, String type) throws Exception {
        String line = "1,1," + type + "," + amount + ",C1,0,0,M1,0,0,0,0";
        StatsWritable s = new StatsWritable();
        s.set(TxParser.parse(line));
        return s;
    }

    /** Combiner correct : fusionner (a,b) puis c == fusionner a,(b,c) == tout d'un coup. */
    @Test public void mergeIsAssociative() throws Exception {
        StatsWritable ab = new StatsWritable(); ab.reset();
        ab.merge(one("10.00", "PAYMENT")); ab.merge(one("30.00", "TRANSFER"));
        StatsWritable left = new StatsWritable(); left.reset();
        left.merge(ab); left.merge(one("20.00", "PAYMENT"));

        StatsWritable bc = new StatsWritable(); bc.reset();
        bc.merge(one("30.00", "TRANSFER")); bc.merge(one("20.00", "PAYMENT"));
        StatsWritable right = new StatsWritable(); right.reset();
        right.merge(one("10.00", "PAYMENT")); right.merge(bc);

        assertEquals(left.toCsv("C1", 1), right.toCsv("C1", 1));
        assertEquals("C1,1,3,60.00,20.0000,30.00,2,1,0,0,0", left.toCsv("C1", 1));
    }

    @Test public void averageIsSumOverCountNotAverageOfAverages() throws Exception {
        // partiel 1 : 1 transaction de 10 ; partiel 2 : 3 transactions de 20 -> moyenne vraie 17.5
        StatsWritable p1 = one("10.00", "PAYMENT");
        StatsWritable p2 = new StatsWritable(); p2.reset();
        for (int i = 0; i < 3; i++) p2.merge(one("20.00", "PAYMENT"));
        StatsWritable all = new StatsWritable(); all.reset();
        all.merge(p1); all.merge(p2);
        assertTrue(all.toCsv("C1", 1).contains(",4,70.00,17.5000,20.00,"));
    }

    @Test public void serializationRoundTrip() throws Exception {
        StatsWritable s = one("12.34", "DEBIT");
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        s.write(new DataOutputStream(bos));
        StatsWritable r = new StatsWritable();
        r.readFields(new DataInputStream(new ByteArrayInputStream(bos.toByteArray())));
        assertEquals(s.toCsv("C1", 9), r.toCsv("C1", 9));
    }
}
