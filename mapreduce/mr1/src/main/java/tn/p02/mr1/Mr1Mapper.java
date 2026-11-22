package tn.p02.mr1;

import java.io.IOException;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.NullWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.lib.output.MultipleOutputs;

/**
 * Mapper MR1 : ligne CSV -> ((nameOrig, step), (1, montant, type)).
 * - en-tete ignore et compte ;
 * - lignes invalides : jamais supprimees en silence -> compteur par motif + fichier /rejected ;
 * - fenetre historique autorisee [p02.min.step, p02.max.step] : toute ligne hors fenetre est
 *   comptee et ecartee (garde-fou anti-fuite : le test ne doit jamais entrer dans les profils).
 */
public class Mr1Mapper extends Mapper<LongWritable, Text, AccountStepKey, StatsWritable> {

    public static final String CONF_MIN_STEP = "p02.min.step";
    public static final String CONF_MAX_STEP = "p02.max.step";
    /** p02.key.mode = account (defaut : profils par compte emetteur) ou type (reference globale par type). */
    public static final String CONF_KEY_MODE = "p02.key.mode";
    public static final String QUALITY = "P02_QUALITY";
    public static final String REJECTED_OUTPUT = "rejected";

    @SuppressWarnings("rawtypes")
    private MultipleOutputs mos;
    private int minStep;
    private int maxStep;
    private boolean keyByType;
    private final AccountStepKey outKey = new AccountStepKey();
    private final StatsWritable outVal = new StatsWritable();

    @SuppressWarnings({"rawtypes", "unchecked"})
    @Override
    protected void setup(Context context) {
        Configuration conf = context.getConfiguration();
        minStep = conf.getInt(CONF_MIN_STEP, 1);
        maxStep = conf.getInt(CONF_MAX_STEP, Integer.MAX_VALUE);
        keyByType = "type".equals(conf.get(CONF_KEY_MODE, "account"));
        mos = new MultipleOutputs(context);
    }

    @SuppressWarnings("unchecked")
    @Override
    protected void map(LongWritable offset, Text value, Context context)
            throws IOException, InterruptedException {
        context.getCounter(QUALITY, "RECORDS_READ").increment(1);
        String line = value.toString();

        if (line.trim().isEmpty()) {
            context.getCounter(QUALITY, "BLANK_LINES").increment(1);
            return;
        }
        if (TxParser.isHeader(line)) {
            context.getCounter(QUALITY, "HEADER_SKIPPED").increment(1);
            return;
        }

        TxParser.Tx tx;
        try {
            tx = TxParser.parse(line);
        } catch (TxParser.BadRecord e) {
            context.getCounter(QUALITY, "REJECTED_" + e.reason.name()).increment(1);
            mos.write(REJECTED_OUTPUT, NullWritable.get(),
                      new Text(e.reason.name() + "\t" + line), "rejected/part");
            return;
        }

        if (tx.step < minStep || tx.step > maxStep) {
            context.getCounter(QUALITY, "OUT_OF_WINDOW").increment(1);
            return;
        }

        outKey.set(keyByType ? TxParser.TYPES[tx.typeIdx] : tx.account, tx.step);
        outVal.set(tx);
        context.write(outKey, outVal);
        context.getCounter(QUALITY, "VALID_RECORDS").increment(1);
    }

    @Override
    protected void cleanup(Context context) throws IOException, InterruptedException {
        mos.close();
    }
}
