package tn.p02.mr2;

import org.apache.hadoop.mapreduce.Partitioner;

/** Tous les steps d'une meme entite vont au meme reducer (partition par entite, pas par (entite, step)). */
public class EntityPartitioner extends Partitioner<EntityStepKey, ProfileWritable> {
    @Override
    public int getPartition(EntityStepKey key, ProfileWritable value, int numPartitions) {
        return (key.getEntityText().hashCode() & Integer.MAX_VALUE) % numPartitions;
    }
}
