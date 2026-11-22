package tn.p02.mr2;

/** Un profil horaire MR1 pour une entite (compte ou type) a un step donne. Montants en centimes. */
public final class ProfileRow {
    public final int step;
    public final long n;          // nombre de transactions
    public final long sumCents;   // somme des montants
    public final long maxCents;   // montant maximum
    public final long ntc;        // nb de TRANSFER + CASH_OUT

    public ProfileRow(int step, long n, long sumCents, long maxCents, long ntc) {
        this.step = step; this.n = n; this.sumCents = sumCents; this.maxCents = maxCents; this.ntc = ntc;
    }
}
