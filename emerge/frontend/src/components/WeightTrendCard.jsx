import React, { useEffect, useState } from "react";
import axios from "axios";
import { API } from "@/App";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter, DialogTrigger } from "@/components/ui/dialog";
import { toast } from "sonner";
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { TrendingDown, TrendingUp, Minus, Scale, Plus } from "lucide-react";

const WeightTrendCard = ({ patientId, onWeightLogged }) => {
  const [trend, setTrend] = useState(null);
  const [loading, setLoading] = useState(true);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [newWeight, setNewWeight] = useState("");
  const [saving, setSaving] = useState(false);

  const fetchTrend = () => {
    axios.get(`${API}/patients/${patientId}/weight-trend?days=30`)
      .then(r => setTrend(r.data))
      .catch(e => console.error(e))
      .finally(() => setLoading(false));
  };

  useEffect(() => { if (patientId) fetchTrend(); }, [patientId]);

  const handleLog = async () => {
    const w = parseFloat(newWeight);
    if (!w || w < 20 || w > 400) {
      toast.error("Please enter a valid weight in kg");
      return;
    }
    setSaving(true);
    try {
      await axios.post(`${API}/patients/weight`, { patient_id: patientId, weight_kg: w });
      toast.success(`Weight logged: ${w} kg`);
      setNewWeight("");
      setDialogOpen(false);
      fetchTrend();
      if (onWeightLogged) onWeightLogged();
    } catch (e) {
      toast.error("Failed to log weight");
    } finally {
      setSaving(false);
    }
  };

  const summary = trend?.summary;
  const change = summary?.change ?? 0;
  const TrendIcon = change < -0.1 ? TrendingDown : change > 0.1 ? TrendingUp : Minus;
  const trendColor = change < -0.1 ? "text-success" : change > 0.1 ? "text-warning" : "text-muted-foreground";

  const chartData = (trend?.trend || []).map(t => ({
    date: t.date?.slice(5),
    weight: t.weight_kg,
  }));

  return (
    <Card className="border-border" data-testid="weight-trend-card">
      <CardHeader className="pb-3">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Scale className="w-5 h-5" />
            Weight Trend (30 days)
          </CardTitle>
          <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
            <DialogTrigger asChild>
              <Button size="sm" variant="outline" data-testid="log-weight-open-button">
                <Plus className="w-4 h-4 mr-1" />
                Log Weight
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Log Today's Weight</DialogTitle>
              </DialogHeader>
              <div className="space-y-3 py-2">
                <Label htmlFor="weight-input">Weight (kg)</Label>
                <Input
                  id="weight-input"
                  type="number"
                  step="0.1"
                  value={newWeight}
                  onChange={(e) => setNewWeight(e.target.value)}
                  placeholder="e.g., 72.5"
                  data-testid="log-weight-input"
                />
              </div>
              <DialogFooter>
                <Button onClick={handleLog} disabled={saving} data-testid="log-weight-submit-button">
                  {saving ? "Saving..." : "Save"}
                </Button>
              </DialogFooter>
            </DialogContent>
          </Dialog>
        </div>
      </CardHeader>
      <CardContent>
        {loading ? (
          <p className="text-sm text-muted-foreground">Loading...</p>
        ) : !summary?.current ? (
          <p className="text-sm text-muted-foreground">No weight logs yet</p>
        ) : (
          <>
            <div className="flex items-baseline gap-6 mb-4">
              <div>
                <p className="text-xs text-muted-foreground">Current</p>
                <p className="text-2xl font-bold text-foreground" data-testid="weight-current">{summary.current} kg</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Change</p>
                <p className={`text-lg font-semibold flex items-center gap-1 ${trendColor}`} data-testid="weight-change">
                  <TrendIcon className="w-4 h-4" />
                  {change > 0 ? "+" : ""}{change} kg
                </p>
              </div>
            </div>
            {chartData.length >= 2 ? (
              <ResponsiveContainer width="100%" height={140}>
                <LineChart data={chartData} margin={{ top: 5, right: 10, left: -10, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E1E4E1" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="#5C635D" />
                  <YAxis tick={{ fontSize: 11 }} stroke="#5C635D" domain={['dataMin - 2', 'dataMax + 2']} />
                  <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} />
                  <Line type="monotone" dataKey="weight" stroke="#3B5A40" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <p className="text-xs text-muted-foreground italic">Log more entries to see a trend</p>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
};

export default WeightTrendCard;
