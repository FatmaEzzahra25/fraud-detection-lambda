package tn.p02.mr1;

import java.io.IOException;

import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

/** Reducer MR1 : un profil horaire par (compte, step) ecrit dans account_step/. */
public class Mr1Reducer extends Reducer<AccountStepKey, StatsWritable, NullWritable, Text> {
    public static final String ACCOUNT_STEP_OUTPUT = "accountstep";

    private MultipleOutputs<NullWritable, Text> mos;
    private final StatsWritable acc = new StatsWritable();
    private final Text line = new Text();

    @Override
    protected void setup(Context context) {
        mos = new MultipleOutputs<NullWritable, Text>(context);
    }

    @Override
    protected void reduce(AccountStepKey key, Iterable<StatsWritable> values, Context context)
            throws IOException, InterruptedException {
        acc.reset();
        for (StatsWritable v : values) acc.merge(v);

        line.set(acc.toCsv(key.getAccount(), key.getStep()));
        mos.write(ACCOUNT_STEP_OUTPUT, NullWritable.get(), line, "account_step/part");

        context.getCounter(Mr1Mapper.QUALITY, "GROUPS_OUT").increment(1);
        if (acc.count == 1) context.getCounter(Mr1Mapper.QUALITY, "GROUPS_SINGLE_TX").increment(1);
    }

    @Override
    protected void cleanup(Context context) throws IOException, InterruptedException {
        mos.close();
    }
}
