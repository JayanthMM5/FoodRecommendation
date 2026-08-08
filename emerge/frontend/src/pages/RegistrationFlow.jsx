import React, { useState } from "react";
import axios from "axios";
import { useNavigate } from "react-router-dom";
import { API } from "@/App";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Checkbox } from "@/components/ui/checkbox";
import { toast } from "sonner";
import { Activity, User, Utensils, HeartPulse, Target, ArrowRight, ArrowLeft, Loader2 } from "lucide-react";

const RegistrationFlow = () => {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  
  const [formData, setFormData] = useState({
    // Demographics
    name: "",
    age: "",
    gender: "Male",
    height: "",
    weight: "",
    dob: "",
    phone: "",
    email: "",
    
    // Lifestyle
    activity_level: "Moderate",
    smoking: false,
    alcohol: false,
    
    // Preferences
    diet_type: "Vegetarian",
    cuisine_preferences: [],
    meal_preferences: [],
    
    // Medical
    diseases: [],
    medications: [],
    allergies: [],
    
    // Goals
    health_goal: "Maintenance"
  });
  
  const [customInputs, setCustomInputs] = useState({
    disease: "",
    medication: "",
    allergy: "",
    cuisine: ""
  });

  const handleInputChange = (field, value) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const addArrayItem = (field, value) => {
    if (value.trim()) {
      setFormData(prev => ({
        ...prev,
        [field]: [...prev[field], value.trim()]
      }));
      setCustomInputs(prev => ({ ...prev, [field.slice(0, -1)]: "" }));
    }
  };

  const removeArrayItem = (field, index) => {
    setFormData(prev => ({
      ...prev,
      [field]: prev[field].filter((_, i) => i !== index)
    }));
  };

  const handleSubmit = async () => {
    setLoading(true);
    try {
      const payload = {
        ...formData,
        age: parseInt(formData.age),
        height: parseFloat(formData.height),
        weight: parseFloat(formData.weight)
      };
      
      const response = await axios.post(`${API}/patients/register`, payload);
      
      toast.success("Registration successful! Your nutrition profile has been created.");
      
      setTimeout(() => {
        navigate(`/dashboard/${response.data.patient_id}`);
      }, 1500);
    } catch (error) {
      console.error("Registration failed:", error);
      toast.error("Registration failed. Please try again.");
      setLoading(false);
    }
  };

  const renderStep = () => {
    switch(step) {
      case 1:
        return (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-3 bg-primary/10 rounded-lg">
                <User className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-foreground">Personal Information</h2>
                <p className="text-sm text-muted-foreground">Tell us about yourself</p>
              </div>
            </div>
            
            <div className="grid grid-cols-2 gap-4">
              <div className="col-span-2">
                <Label htmlFor="name">Full Name</Label>
                <Input
                  id="name"
                  data-testid="registration-name-input"
                  value={formData.name}
                  onChange={(e) => handleInputChange("name", e.target.value)}
                  placeholder="Enter your full name"
                />
              </div>
              
              <div>
                <Label htmlFor="age">Age</Label>
                <Input
                  id="age"
                  data-testid="registration-age-input"
                  type="number"
                  value={formData.age}
                  onChange={(e) => handleInputChange("age", e.target.value)}
                  placeholder="25"
                />
              </div>
              
              <div>
                <Label htmlFor="gender">Gender</Label>
                <Select value={formData.gender} onValueChange={(val) => handleInputChange("gender", val)}>
                  <SelectTrigger data-testid="registration-gender-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Male">Male</SelectItem>
                    <SelectItem value="Female">Female</SelectItem>
                    <SelectItem value="Other">Other</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              
              <div>
                <Label htmlFor="height">Height (cm)</Label>
                <Input
                  id="height"
                  data-testid="registration-height-input"
                  type="number"
                  value={formData.height}
                  onChange={(e) => handleInputChange("height", e.target.value)}
                  placeholder="170"
                />
              </div>
              
              <div>
                <Label htmlFor="weight">Weight (kg)</Label>
                <Input
                  id="weight"
                  data-testid="registration-weight-input"
                  type="number"
                  value={formData.weight}
                  onChange={(e) => handleInputChange("weight", e.target.value)}
                  placeholder="70"
                />
              </div>
              
              <div className="col-span-2">
                <Label htmlFor="dob">Date of Birth</Label>
                <Input
                  id="dob"
                  data-testid="registration-dob-input"
                  type="date"
                  value={formData.dob}
                  onChange={(e) => handleInputChange("dob", e.target.value)}
                />
              </div>
              
              <div>
                <Label htmlFor="phone">Phone</Label>
                <Input
                  id="phone"
                  data-testid="registration-phone-input"
                  value={formData.phone}
                  onChange={(e) => handleInputChange("phone", e.target.value)}
                  placeholder="+1 234 567 8900"
                />
              </div>
              
              <div>
                <Label htmlFor="email">Email</Label>
                <Input
                  id="email"
                  data-testid="registration-email-input"
                  type="email"
                  value={formData.email}
                  onChange={(e) => handleInputChange("email", e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
            </div>
          </div>
        );
      
      case 2:
        return (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-3 bg-primary/10 rounded-lg">
                <Activity className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-foreground">Lifestyle</h2>
                <p className="text-sm text-muted-foreground">Your daily habits</p>
              </div>
            </div>
            
            <div className="space-y-4">
              <div>
                <Label htmlFor="activity_level">Activity Level</Label>
                <Select value={formData.activity_level} onValueChange={(val) => handleInputChange("activity_level", val)}>
                  <SelectTrigger data-testid="registration-activity-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Sedentary">Sedentary (Little to no exercise)</SelectItem>
                    <SelectItem value="Light">Light (1-3 days/week)</SelectItem>
                    <SelectItem value="Moderate">Moderate (3-5 days/week)</SelectItem>
                    <SelectItem value="Active">Active (6-7 days/week)</SelectItem>
                    <SelectItem value="Very Active">Very Active (Physical job + exercise)</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              
              <div className="space-y-3">
                <div className="flex items-center space-x-2">
                  <Checkbox
                    id="smoking"
                    data-testid="registration-smoking-checkbox"
                    checked={formData.smoking}
                    onCheckedChange={(checked) => handleInputChange("smoking", checked)}
                  />
                  <Label htmlFor="smoking" className="cursor-pointer">I smoke</Label>
                </div>
                
                <div className="flex items-center space-x-2">
                  <Checkbox
                    id="alcohol"
                    data-testid="registration-alcohol-checkbox"
                    checked={formData.alcohol}
                    onCheckedChange={(checked) => handleInputChange("alcohol", checked)}
                  />
                  <Label htmlFor="alcohol" className="cursor-pointer">I consume alcohol</Label>
                </div>
              </div>
            </div>
          </div>
        );
      
      case 3:
        return (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-3 bg-primary/10 rounded-lg">
                <Utensils className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-foreground">Food Preferences</h2>
                <p className="text-sm text-muted-foreground">What you like to eat</p>
              </div>
            </div>
            
            <div className="space-y-4">
              <div>
                <Label htmlFor="diet_type">Diet Type</Label>
                <Select value={formData.diet_type} onValueChange={(val) => handleInputChange("diet_type", val)}>
                  <SelectTrigger data-testid="registration-diet-select">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Vegetarian">Vegetarian</SelectItem>
                    <SelectItem value="Non-Vegetarian">Non-Vegetarian</SelectItem>
                    <SelectItem value="Vegan">Vegan</SelectItem>
                    <SelectItem value="Pescatarian">Pescatarian</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              
              <div>
                <Label htmlFor="cuisine">Cuisine Preferences</Label>
                <div className="flex gap-2">
                  <Input
                    id="cuisine"
                    data-testid="registration-cuisine-input"
                    value={customInputs.cuisine}
                    onChange={(e) => setCustomInputs(prev => ({ ...prev, cuisine: e.target.value }))}
                    placeholder="e.g., Indian, Italian, Mediterranean"
                    onKeyPress={(e) => e.key === 'Enter' && addArrayItem('cuisine_preferences', customInputs.cuisine)}
                  />
                  <Button
                    type="button"
                    data-testid="add-cuisine-button"
                    onClick={() => addArrayItem('cuisine_preferences', customInputs.cuisine)}
                    size="sm"
                  >
                    Add
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2 mt-2">
                  {formData.cuisine_preferences.map((item, idx) => (
                    <span key={idx} className="px-3 py-1 bg-primary/10 text-primary rounded-full text-sm flex items-center gap-2">
                      {item}
                      <button onClick={() => removeArrayItem('cuisine_preferences', idx)} className="hover:text-destructive">
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        );
      
      case 4:
        return (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-3 bg-secondary/10 rounded-lg">
                <HeartPulse className="w-6 h-6 text-secondary" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-foreground">Medical Information</h2>
                <p className="text-sm text-muted-foreground">Your health conditions</p>
              </div>
            </div>
            
            <div className="space-y-4">
              <div>
                <Label htmlFor="disease">Diseases / Conditions</Label>
                <div className="flex gap-2">
                  <Input
                    id="disease"
                    data-testid="registration-disease-input"
                    value={customInputs.disease}
                    onChange={(e) => setCustomInputs(prev => ({ ...prev, disease: e.target.value }))}
                    placeholder="e.g., Diabetes, Hypertension, CKD"
                    onKeyPress={(e) => e.key === 'Enter' && addArrayItem('diseases', customInputs.disease)}
                  />
                  <Button
                    type="button"
                    data-testid="add-disease-button"
                    onClick={() => addArrayItem('diseases', customInputs.disease)}
                    size="sm"
                  >
                    Add
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2 mt-2">
                  {formData.diseases.map((item, idx) => (
                    <span key={idx} className="px-3 py-1 bg-secondary/10 text-secondary rounded-full text-sm flex items-center gap-2">
                      {item}
                      <button onClick={() => removeArrayItem('diseases', idx)} className="hover:text-destructive">
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
              
              <div>
                <Label htmlFor="medication">Medications</Label>
                <div className="flex gap-2">
                  <Input
                    id="medication"
                    data-testid="registration-medication-input"
                    value={customInputs.medication}
                    onChange={(e) => setCustomInputs(prev => ({ ...prev, medication: e.target.value }))}
                    placeholder="e.g., Metformin, Lisinopril"
                    onKeyPress={(e) => e.key === 'Enter' && addArrayItem('medications', customInputs.medication)}
                  />
                  <Button
                    type="button"
                    data-testid="add-medication-button"
                    onClick={() => addArrayItem('medications', customInputs.medication)}
                    size="sm"
                  >
                    Add
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2 mt-2">
                  {formData.medications.map((item, idx) => (
                    <span key={idx} className="px-3 py-1 bg-secondary/10 text-secondary rounded-full text-sm flex items-center gap-2">
                      {item}
                      <button onClick={() => removeArrayItem('medications', idx)} className="hover:text-destructive">
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
              
              <div>
                <Label htmlFor="allergy">Allergies</Label>
                <div className="flex gap-2">
                  <Input
                    id="allergy"
                    data-testid="registration-allergy-input"
                    value={customInputs.allergy}
                    onChange={(e) => setCustomInputs(prev => ({ ...prev, allergy: e.target.value }))}
                    placeholder="e.g., Peanuts, Shellfish, Dairy"
                    onKeyPress={(e) => e.key === 'Enter' && addArrayItem('allergies', customInputs.allergy)}
                  />
                  <Button
                    type="button"
                    data-testid="add-allergy-button"
                    onClick={() => addArrayItem('allergies', customInputs.allergy)}
                    size="sm"
                  >
                    Add
                  </Button>
                </div>
                <div className="flex flex-wrap gap-2 mt-2">
                  {formData.allergies.map((item, idx) => (
                    <span key={idx} className="px-3 py-1 bg-secondary/10 text-secondary rounded-full text-sm flex items-center gap-2">
                      {item}
                      <button onClick={() => removeArrayItem('allergies', idx)} className="hover:text-destructive">
                        ×
                      </button>
                    </span>
                  ))}
                </div>
              </div>
            </div>
          </div>
        );
      
      case 5:
        return (
          <div className="space-y-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="p-3 bg-primary/10 rounded-lg">
                <Target className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h2 className="text-2xl font-bold text-foreground">Health Goals</h2>
                <p className="text-sm text-muted-foreground">What you want to achieve</p>
              </div>
            </div>
            
            <div>
              <Label htmlFor="health_goal">Primary Goal</Label>
              <Select value={formData.health_goal} onValueChange={(val) => handleInputChange("health_goal", val)}>
                <SelectTrigger data-testid="registration-goal-select">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Weight Loss">Weight Loss</SelectItem>
                  <SelectItem value="Weight Gain">Weight Gain</SelectItem>
                  <SelectItem value="Maintenance">Maintenance</SelectItem>
                  <SelectItem value="Muscle Building">Muscle Building</SelectItem>
                  <SelectItem value="Disease Management">Disease Management</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        );
      
      default:
        return null;
    }
  };

  return (
    <div className="min-h-screen bg-background py-8 px-4">
      <div className="max-w-2xl mx-auto">
        <div className="mb-8 text-center">
          <h1 className="text-4xl font-bold text-primary mb-2">Nutrition DNA</h1>
          <p className="text-muted-foreground">Your Permanent Nutrition Profile</p>
        </div>
        
        {/* Progress Bar */}
        <div className="mb-8">
          <div className="flex justify-between mb-2">
            {[1, 2, 3, 4, 5].map((s) => (
              <div
                key={s}
                className={`w-full h-2 mx-1 rounded-full transition-colors ${
                  s <= step ? 'bg-primary' : 'bg-border'
                }`}
              />
            ))}
          </div>
          <p className="text-sm text-center text-muted-foreground">Step {step} of 5</p>
        </div>
        
        <Card className="border-border shadow-sm">
          <CardContent className="p-8">
            <div className="fade-in">
              {renderStep()}
            </div>
            
            <div className="flex justify-between mt-8">
              {step > 1 && (
                <Button
                  variant="outline"
                  onClick={() => setStep(step - 1)}
                  data-testid="registration-back-button"
                >
                  <ArrowLeft className="w-4 h-4 mr-2" />
                  Back
                </Button>
              )}
              
              {step < 5 ? (
                <Button
                  className="ml-auto"
                  onClick={() => setStep(step + 1)}
                  data-testid="registration-next-button"
                >
                  Next
                  <ArrowRight className="w-4 h-4 ml-2" />
                </Button>
              ) : (
                <Button
                  className="ml-auto"
                  onClick={handleSubmit}
                  disabled={loading}
                  data-testid="registration-submit-button"
                >
                  {loading ? (
                    <>
                      <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                      Creating Profile...
                    </>
                  ) : (
                    'Complete Registration'
                  )}
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default RegistrationFlow;
