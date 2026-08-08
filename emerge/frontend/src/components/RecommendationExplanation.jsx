import React from "react";
import { CheckCircle2, AlertTriangle, Info } from "lucide-react";

const iconFor = (icon, severity) => {
  if (icon === "alert" || severity === "high") return <AlertTriangle className="w-4 h-4 text-warning flex-shrink-0 mt-0.5" />;
  if (icon === "check") return <CheckCircle2 className="w-4 h-4 text-success flex-shrink-0 mt-0.5" />;
  return <Info className="w-4 h-4 text-primary flex-shrink-0 mt-0.5" />;
};

const RecommendationExplanation = ({ explanations = [] }) => {
  if (!explanations || explanations.length === 0) return null;

  return (
    <div className="mt-3 p-3 bg-primary/[0.03] rounded-lg border border-border" data-testid="recommendation-explanation">
      <p className="text-xs font-semibold text-muted-foreground mb-2 uppercase tracking-wide">Recommended because</p>
      <ul className="space-y-1.5">
        {explanations.map((e, i) => (
          <li key={i} className="flex items-start gap-2 text-sm">
            {iconFor(e.icon, e.severity)}
            <div className="flex-1">
              <span className="text-foreground">{e.text}</span>
              {e.source && (
                <span className="text-xs text-muted-foreground ml-2">({e.source})</span>
              )}
              {e.citation && (
                <p className="text-xs text-muted-foreground mt-0.5 italic">{e.citation}</p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
};

export default RecommendationExplanation;
