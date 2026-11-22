package tn.p02.mr2;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Coeur de MR2, sans dependance Hadoop (testable seul).
 *
 * REGLE ANTI-FUITE : les indicateurs d'un step s n'utilisent QUE des profils dont step < s.
 * Aucune valeur fictive : sans historique, les statistiques sont VIDES et has_history = 0.
 */
public final class FeatureCalc {

    private FeatureCalc() { }

    static String dec(long cents) { return BigDecimal.valueOf(cents, 2).toPlainString(); }

    static String mean4(long sumCents, long n) {
        return BigDecimal.valueOf(sumCents, 2).divide(BigDecimal.valueOf(n), 4, RoundingMode.HALF_UP).toPlainString();
    }

    static String ratio4(long num, long den) {
        return BigDecimal.valueOf(num).divide(BigDecimal.valueOf(den), 4, RoundingMode.HALF_UP).toPlainString();
    }

    private static List<ProfileRow> sorted(List<ProfileRow> entries) {
        List<ProfileRow> s = new ArrayList<ProfileRow>(entries);
        s.sort(Comparator.comparingInt(r -> r.step));   // tri stable : filet de securite
        return s;
    }

    /**
     * Une ligne par (entite, step) present :
     * entite,step,n_w,somme_w,n_hist,somme_hist,moyenne_hist,max_hist,taux_transfer_cashout_hist,
     * dernier_step_passe,has_history
     * - *_w    : fenetre des `window` steps precedents [step-window, step-1]
     * - *_hist : tout le passe strict (step' < step)
     */
    public static List<String> features(String entity, List<ProfileRow> entries, int window) {
        List<ProfileRow> s = sorted(entries);
        List<String> out = new ArrayList<String>();
        for (ProfileRow cur : s) {
            long nH = 0, sumH = 0, maxH = 0, tcH = 0, nW = 0, sumW = 0;
            int last = -1;
            for (ProfileRow p : s) {
                if (p.step >= cur.step) continue;           // STRICTEMENT passe
                nH += p.n; sumH += p.sumCents; tcH += p.ntc;
                if (p.maxCents > maxH) maxH = p.maxCents;
                if (p.step > last) last = p.step;
                if (p.step >= cur.step - window) { nW += p.n; sumW += p.sumCents; }
            }
            StringBuilder sb = new StringBuilder();
            sb.append(entity).append(',').append(cur.step);
            if (nH == 0) {
                for (int i = 0; i < 8; i++) sb.append(',');      // 8 champs vides = valeur manquante
                sb.append(",0");
            } else {
                sb.append(',').append(nW).append(',').append(dec(sumW))
                  .append(',').append(nH).append(',').append(dec(sumH))
                  .append(',').append(mean4(sumH, nH)).append(',').append(dec(maxH))
                  .append(',').append(ratio4(tcH, nH)).append(',').append(last).append(",1");
            }
            out.add(sb.toString());
        }
        return out;
    }

    /**
     * Vue batch gelee a asOfStep (une ligne par entite connue a cette date), ou null :
     * entite,as_of_step,n_hist,somme_hist,moyenne_hist,max_hist,taux_transfer_cashout_hist,
     * dernier_step,n_w,somme_w,version_vue
     * - *_hist : tous les steps <= asOfStep ; *_w : fenetre [asOfStep-window+1, asOfStep]
     */
    public static String snapshot(String entity, List<ProfileRow> entries, int asOfStep, int window, String version) {
        long nH = 0, sumH = 0, maxH = 0, tcH = 0, nW = 0, sumW = 0;
        int last = -1;
        for (ProfileRow p : entries) {
            if (p.step > asOfStep) continue;
            nH += p.n; sumH += p.sumCents; tcH += p.ntc;
            if (p.maxCents > maxH) maxH = p.maxCents;
            if (p.step > last) last = p.step;
            if (p.step >= asOfStep - window + 1) { nW += p.n; sumW += p.sumCents; }
        }
        if (nH == 0) return null;
        return entity + "," + asOfStep + "," + nH + "," + dec(sumH) + "," + mean4(sumH, nH) + ","
                + dec(maxH) + "," + ratio4(tcH, nH) + "," + last + "," + nW + "," + dec(sumW) + "," + version;
    }
}
