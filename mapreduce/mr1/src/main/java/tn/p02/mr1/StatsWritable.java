package tn.p02.mr1;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;

import org.apache.hadoop.io.Writable;

/**
 * Valeur MR1 : representation ASSOCIATIVE (effectif + somme + max + histogramme de types).
 * On ne stocke jamais une moyenne : elle est calculee a la fin (somme / effectif), donc
 * le Combiner peut fusionner des resultats partiels sans erreur.
 */
public class StatsWritable implements Writable {
    long count;
    long sumCents;
    long maxCents;
    final long[] types = new long[TxParser.TYPES.length];

    public StatsWritable() { }

    /** Initialise a partir d'une seule transaction (sortie du Mapper). */
    public void set(TxParser.Tx tx) {
        count = 1;
        sumCents = tx.cents;
        maxCents = tx.cents;
        java.util.Arrays.fill(types, 0L);
        types[tx.typeIdx] = 1;
    }

    public void reset() {
        count = 0; sumCents = 0; maxCents = 0;
        java.util.Arrays.fill(types, 0L);
    }

    public void merge(StatsWritable o) {
        count += o.count;
        sumCents += o.sumCents;
        if (o.maxCents > maxCents) maxCents = o.maxCents;
        for (int i = 0; i < types.length; i++) types[i] += o.types[i];
    }

    @Override
    public void write(DataOutput out) throws IOException {
        out.writeLong(count);
        out.writeLong(sumCents);
        out.writeLong(maxCents);
        for (long t : types) out.writeLong(t);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        count = in.readLong();
        sumCents = in.readLong();
        maxCents = in.readLong();
        for (int i = 0; i < types.length; i++) types[i] = in.readLong();
    }

    /**
     * Ligne de sortie :
     * compte,step,nbTransactions,sommeMontants,montantMoyen,montantMaximum,
     * n_PAYMENT,n_TRANSFER,n_CASH_OUT,n_CASH_IN,n_DEBIT
     */
    public String toCsv(String account, int step) {
        BigDecimal sum = BigDecimal.valueOf(sumCents, 2);
        BigDecimal avg = sum.divide(BigDecimal.valueOf(count), 4, RoundingMode.HALF_UP);
        StringBuilder sb = new StringBuilder();
        sb.append(account).append(',').append(step).append(',').append(count).append(',')
          .append(sum.toPlainString()).append(',').append(avg.toPlainString()).append(',')
          .append(BigDecimal.valueOf(maxCents, 2).toPlainString());
        for (long t : types) sb.append(',').append(t);
        return sb.toString();
    }
}
