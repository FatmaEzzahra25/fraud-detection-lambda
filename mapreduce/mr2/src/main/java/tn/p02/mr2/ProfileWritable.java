package tn.p02.mr2;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;

import org.apache.hadoop.io.Writable;

/** Valeur MR2 : un profil horaire (step, n, somme, max, nb TRANSFER+CASH_OUT). */
public class ProfileWritable implements Writable {
    int step;
    long n, sumCents, maxCents, ntc;

    public ProfileWritable() { }

    public void set(ProfileRow r) { step = r.step; n = r.n; sumCents = r.sumCents; maxCents = r.maxCents; ntc = r.ntc; }

    public ProfileRow toRow() { return new ProfileRow(step, n, sumCents, maxCents, ntc); }

    @Override public void write(DataOutput out) throws IOException {
        out.writeInt(step); out.writeLong(n); out.writeLong(sumCents); out.writeLong(maxCents); out.writeLong(ntc);
    }

    @Override public void readFields(DataInput in) throws IOException {
        step = in.readInt(); n = in.readLong(); sumCents = in.readLong(); maxCents = in.readLong(); ntc = in.readLong();
    }
}
