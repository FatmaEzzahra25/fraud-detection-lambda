package tn.p02.mr2;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;

import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.WritableComparable;

/**
 * Cle composite MR2 (tri secondaire) : (entite, step).
 * - Tri complet : entite puis step croissant -> le reducer recoit les steps dans l'ordre du temps.
 * - Partitionnement et groupement : par entite seulement (voir EntityPartitioner / EntityGroupingComparator).
 */
public class EntityStepKey implements WritableComparable<EntityStepKey> {
    private final Text entity = new Text();
    private int step;

    public EntityStepKey() { }

    public void set(String entity, int step) { this.entity.set(entity); this.step = step; }
    public String getEntity() { return entity.toString(); }
    public Text getEntityText() { return entity; }
    public int getStep() { return step; }

    @Override public void write(DataOutput out) throws IOException { entity.write(out); out.writeInt(step); }
    @Override public void readFields(DataInput in) throws IOException { entity.readFields(in); step = in.readInt(); }

    @Override public int compareTo(EntityStepKey o) {
        int c = entity.compareTo(o.entity);
        return c != 0 ? c : Integer.compare(step, o.step);
    }

    @Override public int hashCode() { return entity.hashCode() * 163 + step; }

    @Override public boolean equals(Object o) {
        if (!(o instanceof EntityStepKey)) return false;
        EntityStepKey k = (EntityStepKey) o;
        return step == k.step && entity.equals(k.entity);
    }

    @Override public String toString() { return entity + "@" + step; }
}
