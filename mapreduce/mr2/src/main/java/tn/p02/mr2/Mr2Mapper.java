package tn.p02.mr2;

import java.io.IOException;

import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

/** Mapper MR2 : ligne MR1 -> ((entite, step), profil). Lignes invalides comptees et ecrites dans /rejected. */
public class Mr2Mapper extends Mapper<LongWritable, Text, EntityStepKey, ProfileWritable> {

    public static final String QUALITY = "P02_QUALITY";
    public static final String REJECTED_OUTPUT = "rejected";

    @SuppressWarnings("rawtypes")
    private MultipleOutputs mos;
    private final EntityStepKey outKey = new EntityStepKey();
    private final ProfileWritable outVal = new ProfileWritable();

    @SuppressWarnings({"rawtypes", "unchecked"})
    @Override
    protected void setup(Context context) {
        mos = new MultipleOutputs(context);
    }

    @SuppressWarnings("unchecked")
    @Override
    protected void map(LongWritable offset, Text value, Context context) throws IOException, InterruptedException {
        context.getCounter(QUALITY, "RECORDS_READ").increment(1);
        String line = value.toString();
        if (line.trim().isEmpty()) {
            context.getCounter(QUALITY, "BLANK_LINES").increment(1);
            return;
        }
        Mr1Line.Parsed p;
        try {
            p = Mr1Line.parse(line);
        } catch (Mr1Line.BadLine e) {
            context.getCounter(QUALITY, "REJECTED_" + e.reason.name()).increment(1);
            mos.write(REJECTED_OUTPUT, NullWritable.get(), new Text(e.reason.name() + "\t" + line), "rejected/part");
            return;
        }
        outKey.set(p.entity, p.row.step);
        outVal.set(p.row);
        context.write(outKey, outVal);
        context.getCounter(QUALITY, "VALID_RECORDS").increment(1);
    }

    @Override
    protected void cleanup(Context context) throws IOException, InterruptedException {
        mos.close();
    }
}
