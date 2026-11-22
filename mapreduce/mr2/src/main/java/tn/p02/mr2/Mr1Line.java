package tn.p02.mr2;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Lecture d'une ligne de sortie MR1 :
 * entite,step,n,somme,moyenne,max,n_PAYMENT,n_TRANSFER,n_CASH_OUT,n_CASH_IN,n_DEBIT
 * (la moyenne est ignoree : on recalcule toujours somme / effectif).
 */
public final class Mr1Line {

    public enum Reject { WRONG_FIELD_COUNT, BAD_STEP, BAD_NUMBER, NEGATIVE_VALUE, EMPTY_ENTITY }

    public static final int N_FIELDS = 11;

    public static final class Parsed {
        public final String entity;
        public final ProfileRow row;
        Parsed(String entity, ProfileRow row) { this.entity = entity; this.row = row; }
    }

    public static final class BadLine extends Exception {
        private static final long serialVersionUID = 1L;
        public final Reject reason;
        BadLine(Reject r) { super(r.name(), null, false, false); this.reason = r; }
    }

    private Mr1Line() { }

    private static long cents(String s) throws BadLine {
        try {
            return new BigDecimal(s.trim()).movePointRight(2).setScale(0, RoundingMode.HALF_UP).longValueExact();
        } catch (NumberFormatException | ArithmeticException e) {
            throw new BadLine(Reject.BAD_NUMBER);
        }
    }

    private static long count(String s) throws BadLine {
        try {
            return Long.parseLong(s.trim());
        } catch (NumberFormatException e) {
            throw new BadLine(Reject.BAD_NUMBER);
        }
    }

    public static Parsed parse(String line) throws BadLine {
        String[] f = line.split(",", -1);
        if (f.length != N_FIELDS) throw new BadLine(Reject.WRONG_FIELD_COUNT);
        String entity = f[0].trim();
        if (entity.isEmpty()) throw new BadLine(Reject.EMPTY_ENTITY);
        int step;
        try {
            step = Integer.parseInt(f[1].trim());
        } catch (NumberFormatException e) {
            throw new BadLine(Reject.BAD_STEP);
        }
        if (step < 1) throw new BadLine(Reject.BAD_STEP);
        long n = count(f[2]);
        long sum = cents(f[3]);
        long max = cents(f[5]);
        long nTransfer = count(f[7]);
        long nCashOut = count(f[8]);
        if (n < 1 || sum < 0 || max < 0 || nTransfer < 0 || nCashOut < 0) throw new BadLine(Reject.NEGATIVE_VALUE);
        return new Parsed(entity, new ProfileRow(step, n, sum, max, nTransfer + nCashOut));
    }
}
