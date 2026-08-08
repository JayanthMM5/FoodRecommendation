import React, { useEffect, useState } from "react";
import axios from "axios";
import { API } from "@/App";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Award, Flame } from "lucide-react";

const ComplianceCard = ({ patientId, refreshKey }) => {
  const [data, setData] = useState(null);

  useEffect(() => {
    if (!patientId) return;
    axios.get(`${API}/patients/${patientId}/compliance?days=7`)
      .then(r => setData(r.data))
      .catch(e => console.error(e));
  }, [patientId, refreshKey]);

  if (!data) return null;

  return (
    <Card className="border-border" data-testid="compliance-card">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-3">
          <div className="p-2 bg-primary/10 rounded-lg">
            <Award className="w-5 h-5 text-primary" />
          </div>
          <span className="text-xs font-medium text-muted-foreground">COMPLIANCE</span>
        </div>
        <div className="space-y-2">
          <div className="flex items-baseline gap-2">
            <span className="text-2xl font-bold text-foreground" data-testid="compliance-percent">{data.compliance_percent}%</span>
            <span className="text-sm text-muted-foreground">7-day</span>
          </div>
          <Progress value={data.compliance_percent} className="h-2" />
          {data.current_streak_days > 0 && (
            <div className="flex items-center gap-1 text-xs text-secondary font-medium pt-1" data-testid="compliance-streak">
              <Flame className="w-3 h-3" />
              {data.current_streak_days}-day streak
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
};

export default ComplianceCard;
