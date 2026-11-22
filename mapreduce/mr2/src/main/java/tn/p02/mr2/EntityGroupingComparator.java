package tn.p02.mr2;

import org.apache.hadoop.io.WritableComparable;
import org.apache.hadoop.io.WritableComparator;

/** Groupement : un seul appel reduce() par entite, qui voit ses steps tries du plus ancien au plus recent. */
public class EntityGroupingComparator extends WritableComparator {
    public EntityGroupingComparator() { super(EntityStepKey.class, true); }

    @SuppressWarnings("rawtypes")
    @Override
    public int compare(WritableComparable a, WritableComparable b) {
        return ((EntityStepKey) a).getEntityText().compareTo(((EntityStepKey) b).getEntityText());
    }
}
