package tn.p02.mr2;

import static org.junit.Assert.*;

import java.util.*;

import org.junit.Test;

public class FeatureCalcTest {

    private static ProfileRow r(int step, long n, long sumCents, long maxCents, long ntc) {
        return new ProfileRow(step, n, sumCents, maxCents, ntc);
    }

    /** Compte A du jeu de jouet (calcule a la main, voir tests/mr2_toy/README.md). Fenetre = 2. */
    private static List<ProfileRow> accountA() {
        return Arrays.asList(r(1, 2, 3000, 2000, 1), r(2, 1, 10000, 10000, 1), r(4, 3, 6000, 4000, 0));
    }

    @Test public void featuresAccountA() {
        List<String> f = FeatureCalc.features("A", accountA(), 2);
        assertEquals(Arrays.asList(
            "A,1,,,,,,,,,0",
            "A,2,2,30.00,2,30.00,15.0000,20.00,0.5000,1,1",
            "A,4,1,100.00,3,130.00,43.3333,100.00,0.6667,2,1"), f);
    }

    @Test public void firstWindowIsMissingNotZero() {
        String first = FeatureCalc.features("A", accountA(), 2).get(0);
        assertEquals("A,1,,,,,,,,,0", first);       // valeur manquante signalee, pas de statistique fictive
        assertEquals(10, first.split(",", -1).length - 1);
    }

    @Test public void missingHourIsHandled() {
        // step 3 absent : A@4 voit [2,3] -> seulement le step 2 ; le step 1 est hors fenetre mais reste dans *_hist
        String a4 = FeatureCalc.features("A", accountA(), 2).get(2);
        assertTrue(a4.startsWith("A,4,1,100.00,3,130.00,"));
    }

    /** T03 : modifier une transaction du step s+1 ne change PAS les caracteristiques du step s (ni avant). */
    @Test public void noFutureLeakage() {
        List<ProfileRow> original = accountA();
        List<ProfileRow> modified = new ArrayList<ProfileRow>(original);
        modified.set(2, r(4, 9, 90000, 50000, 7));          // on modifie le step 4
        List<String> fo = FeatureCalc.features("A", original, 2);
        List<String> fm = FeatureCalc.features("A", modified, 2);
        assertEquals(fo, fm);   // les caracteristiques de TOUS les steps sont inchangees :
                                // celles du step 4 ne dependent que des steps < 4
        // la vue batch (gelee APRES le step 4) est la seule a voir le changement
        assertNotEquals(FeatureCalc.snapshot("A", original, 10, 2, "v1"),
                        FeatureCalc.snapshot("A", modified, 10, 2, "v1"));
        // geler AVANT le step 4 : la modification n'a aucun effet
        assertEquals(FeatureCalc.snapshot("A", original, 3, 2, "v1"),
                     FeatureCalc.snapshot("A", modified, 3, 2, "v1"));
        // et un step INSERE apres s ne change rien avant lui
        List<ProfileRow> extended = new ArrayList<ProfileRow>(original);
        extended.add(r(5, 1, 123456, 123456, 1));
        List<String> fe = FeatureCalc.features("A", extended, 2);
        assertEquals(fo, fe.subList(0, 3));
    }

    @Test public void orderOfInputDoesNotMatter() {
        List<ProfileRow> shuffled = new ArrayList<ProfileRow>(accountA());
        Collections.reverse(shuffled);
        assertEquals(FeatureCalc.features("A", accountA(), 2), FeatureCalc.features("A", shuffled, 2));
    }

    @Test public void noHistoryInWindowButOlderHistory() {
        List<ProfileRow> c = Arrays.asList(r(1, 1, 700, 700, 0), r(9, 2, 5000, 3000, 2));
        assertEquals("C,9,0,0.00,1,7.00,7.0000,7.00,0.0000,1,1", FeatureCalc.features("C", c, 2).get(1));
    }

    @Test public void snapshotFrozenAtAsOf() {
        assertEquals("A,10,6,190.00,31.6667,100.00,0.3333,4,0,0.00,v1", FeatureCalc.snapshot("A", accountA(), 10, 2, "v1"));
        List<ProfileRow> c = Arrays.asList(r(1, 1, 700, 700, 0), r(9, 2, 5000, 3000, 2));
        assertEquals("C,10,3,57.00,19.0000,30.00,0.6667,9,2,50.00,v1", FeatureCalc.snapshot("C", c, 10, 2, "v1"));
    }

    @Test public void snapshotIgnoresTheFutureAndCanBeNull() {
        List<ProfileRow> late = Arrays.asList(r(600, 1, 100, 100, 0));
        assertNull(FeatureCalc.snapshot("Z", late, 500, 24, "v1"));       // entite inconnue a la date de gel
        List<ProfileRow> mix = Arrays.asList(r(10, 1, 100, 100, 0), r(600, 5, 99999, 99999, 5));
        assertEquals("Z,500,1,1.00,1.0000,1.00,0.0000,10,0,0.00,v1", FeatureCalc.snapshot("Z", mix, 500, 24, "v1"));
    }
}
