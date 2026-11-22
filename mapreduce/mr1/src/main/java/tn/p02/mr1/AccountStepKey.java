package tn.p02.mr1;

import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;

import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.WritableComparable;

/**
 * Cle composite MR1 : (compte emetteur, step).
 * Tri : par compte puis par step croissant -> le Shuffle/Sort regroupe toutes les
 * transactions d'un meme compte et d'un meme step chez le meme reducer.
 */
public class AccountStepKey implements WritableComparable<AccountStepKey> {
    private final Text account = new Text();
    private int step;

    public AccountStepKey() { }

    public void set(String account, int step) {
        this.account.set(account);
        this.step = step;
    }

    public String getAccount() { return account.toString(); }
    public int getStep() { return step; }

    @Override
    public void write(DataOutput out) throws IOException {
        account.write(out);
        out.writeInt(step);
    }

    @Override
    public void readFields(DataInput in) throws IOException {
        account.readFields(in);
        step = in.readInt();
    }

    @Override
    public int compareTo(AccountStepKey o) {
        int c = account.compareTo(o.account);
        return c != 0 ? c : Integer.compare(step, o.step);
    }

    @Override
    public int hashCode() { return account.hashCode() * 163 + step; }

    @Override
    public boolean equals(Object o) {
        if (!(o instanceof AccountStepKey)) return false;
        AccountStepKey k = (AccountStepKey) o;
        return step == k.step && account.equals(k.account);
    }

    @Override
    public String toString() { return account + "@" + step; }
}
