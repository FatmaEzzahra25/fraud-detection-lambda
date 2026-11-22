package tn.p02.mr1;

import java.math.BigDecimal;
import java.math.RoundingMode;

/**
 * Lecture d'une ligne du CSV d'historique (train.csv) :
 * event_id,step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,nameDest,
 * oldbalanceDest,newbalanceDest,isFraud,isFlaggedFraud
 *
 * Seuls step, type, amount, nameOrig sont utilises. isFraud, isFlaggedFraud et les
 * 4 soldes ne sont JAMAIS lus (politique anti-fuite du cahier des charges).
 * Les montants sont convertis en centimes (long) : sommes exactes, combiner associatif.
 */
public final class TxParser {

    public enum Reject { WRONG_FIELD_COUNT, BAD_STEP, BAD_AMOUNT, NEGATIVE_AMOUNT, EMPTY_ACCOUNT, UNKNOWN_TYPE }

    public static final String[] TYPES = {"PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"};
    public static final int N_FIELDS = 12;

    private static final int F_STEP = 1, F_TYPE = 2, F_AMOUNT = 3, F_ORIG = 4;

    public static final class Tx {
        public final String account;
        public final int step;
        public final int typeIdx;
        public final long cents;
        Tx(String account, int step, int typeIdx, long cents) {
            this.account = account; this.step = step; this.typeIdx = typeIdx; this.cents = cents;
        }
    }

    /** Ligne rejetee, avec le motif (compte dans les compteurs et ecrite dans /rejected). */
    public static final class BadRecord extends Exception {
        private static final long serialVersionUID = 1L;
        public final Reject reason;
        BadRecord(Reject reason) { super(reason.name(), null, false, false); this.reason = reason; }
    }

    private TxParser() { }

    public static boolean isHeader(String line) {
        return line.startsWith("event_id,");
    }

    public static Tx parse(String line) throws BadRecord {
        String[] f = line.split(",", -1);
        if (f.length != N_FIELDS) throw new BadRecord(Reject.WRONG_FIELD_COUNT);

        int step;
        try {
            step = Integer.parseInt(f[F_STEP].trim());
        } catch (NumberFormatException e) {
            throw new BadRecord(Reject.BAD_STEP);
        }
        if (step < 1) throw new BadRecord(Reject.BAD_STEP);

        String type = f[F_TYPE].trim();
        int typeIdx = -1;
        for (int i = 0; i < TYPES.length; i++) {
            if (TYPES[i].equals(type)) { typeIdx = i; break; }
        }
        if (typeIdx < 0) throw new BadRecord(Reject.UNKNOWN_TYPE);

        long cents;
        try {
            cents = new BigDecimal(f[F_AMOUNT].trim()).movePointRight(2)
                    .setScale(0, RoundingMode.HALF_UP).longValueExact();
        } catch (NumberFormatException | ArithmeticException e) {
            throw new BadRecord(Reject.BAD_AMOUNT);
        }
        if (cents < 0) throw new BadRecord(Reject.NEGATIVE_AMOUNT);

        String account = f[F_ORIG].trim();
        if (account.isEmpty()) throw new BadRecord(Reject.EMPTY_ACCOUNT);

        return new Tx(account, step, typeIdx, cents);
    }
}
