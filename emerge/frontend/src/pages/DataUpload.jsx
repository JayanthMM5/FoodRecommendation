import React, { useState, useEffect } from "react";
import axios from "axios";
import { API } from "@/App";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Upload, FileText, CheckCircle, XCircle, Database, RefreshCw } from "lucide-react";

const DataUpload = () => {
  const [files, setFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadedDatasets, setUploadedDatasets] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchUploadedDatasets();
  }, []);

  const fetchUploadedDatasets = async () => {
    try {
      const response = await axios.get(`${API}/admin/datasets`);
      setUploadedDatasets(response.data.files);
      setLoading(false);
    } catch (error) {
      console.error("Failed to fetch datasets:", error);
      setLoading(false);
    }
  };

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    setFiles(selectedFiles);
  };

  const handleUpload = async () => {
    if (files.length === 0) {
      toast.error("Please select files to upload");
      return;
    }

    setUploading(true);
    const formData = new FormData();
    
    files.forEach((file) => {
      formData.append("files", file);
    });

    try {
      const response = await axios.post(`${API}/admin/upload-multiple`, formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });

      toast.success(`Successfully uploaded ${response.data.uploaded} file(s)`);
      
      if (response.data.failed > 0) {
        toast.warning(`${response.data.failed} file(s) failed to upload`);
      }

      setFiles([]);
      fetchUploadedDatasets();
    } catch (error) {
      console.error("Upload failed:", error);
      toast.error("Failed to upload files");
    } finally {
      setUploading(false);
    }
  };

  const requiredFiles = [
    "food_id_ingredients_data_1_Cleaned.csv",
    "food_id_nutrients_data_2_Final.csv",
    "Disease_Nutrition_Dataset_Mapped.csv",
    "Cleaned_Medication_Food_Interactions (3).csv",
    "Medication_Nutrient_Effects_Mapped.csv",
    "Medication_Restrictions_Mapped.csv",
    "Medical_Nutrition_Knowledge_Base.csv"
  ];

  return (
    <div className="min-h-screen bg-background p-8">
      <div className="max-w-5xl mx-auto">
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-primary mb-2">Dataset Management</h1>
          <p className="text-muted-foreground">Upload your nutrition, disease, and medication datasets</p>
        </div>

        {/* Upload Section */}
        <Card className="mb-8 border-border">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Upload className="w-5 h-5" />
              Upload Datasets
            </CardTitle>
            <CardDescription>
              Select multiple CSV files from your Google Drive folder
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              <div className="border-2 border-dashed border-border rounded-lg p-8 text-center">
                <input
                  type="file"
                  multiple
                  accept=".csv"
                  onChange={handleFileChange}
                  className="hidden"
                  id="file-upload"
                />
                <label htmlFor="file-upload" className="cursor-pointer">
                  <div className="flex flex-col items-center gap-2">
                    <Upload className="w-12 h-12 text-muted-foreground" />
                    <p className="text-sm text-muted-foreground">
                      Click to select CSV files or drag and drop
                    </p>
                  </div>
                </label>
              </div>

              {files.length > 0 && (
                <div className="space-y-2">
                  <p className="text-sm font-medium">Selected Files ({files.length}):</p>
                  <div className="grid grid-cols-2 gap-2">
                    {files.map((file, idx) => (
                      <div key={idx} className="flex items-center gap-2 p-2 bg-primary/5 rounded">
                        <FileText className="w-4 h-4 text-primary" />
                        <span className="text-sm truncate">{file.name}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <Button
                onClick={handleUpload}
                disabled={uploading || files.length === 0}
                className="w-full"
                data-testid="upload-datasets-button"
              >
                {uploading ? (
                  <>
                    <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                    Uploading...
                  </>
                ) : (
                  <>
                    <Upload className="w-4 h-4 mr-2" />
                    Upload Files
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Required Files Checklist */}
        <Card className="mb-8 border-border">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="w-5 h-5" />
              Required Datasets
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {requiredFiles.map((filename) => {
                const isUploaded = uploadedDatasets.some(d => d.filename === filename);
                return (
                  <div key={filename} className="flex items-center gap-3 p-3 rounded border border-border">
                    {isUploaded ? (
                      <CheckCircle className="w-5 h-5 text-success flex-shrink-0" />
                    ) : (
                      <XCircle className="w-5 h-5 text-muted-foreground flex-shrink-0" />
                    )}
                    <span className={`text-sm ${isUploaded ? 'text-foreground' : 'text-muted-foreground'}`}>
                      {filename}
                    </span>
                    {isUploaded && uploadedDatasets.find(d => d.filename === filename) && (
                      <span className="text-xs text-muted-foreground ml-auto">
                        {uploadedDatasets.find(d => d.filename === filename).rows} rows
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>

        {/* Uploaded Datasets */}
        <Card className="border-border">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle className="flex items-center gap-2">
                  <Database className="w-5 h-5" />
                  Uploaded Datasets ({uploadedDatasets.length})
                </CardTitle>
              </div>
              <Button variant="outline" size="sm" onClick={fetchUploadedDatasets}>
                <RefreshCw className="w-4 h-4 mr-2" />
                Refresh
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {loading ? (
              <p className="text-sm text-muted-foreground">Loading...</p>
            ) : uploadedDatasets.length === 0 ? (
              <p className="text-sm text-muted-foreground">No datasets uploaded yet</p>
            ) : (
              <div className="space-y-3">
                {uploadedDatasets.map((dataset, idx) => (
                  <div key={idx} className="p-4 border border-border rounded-lg">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <p className="font-medium text-sm">{dataset.filename}</p>
                        <div className="flex gap-4 mt-2 text-xs text-muted-foreground">
                          <span>{dataset.rows} rows</span>
                          <span>{dataset.columns} columns</span>
                          <span>{Math.round(dataset.size_kb)} KB</span>
                        </div>
                        {dataset.column_names && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {dataset.column_names.slice(0, 5).map((col, i) => (
                              <span key={i} className="px-2 py-1 bg-primary/5 text-primary text-xs rounded">
                                {col}
                              </span>
                            ))}
                            {dataset.column_names.length > 5 && (
                              <span className="px-2 py-1 text-muted-foreground text-xs">
                                +{dataset.column_names.length - 5} more
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Ingestion Instructions */}
        {uploadedDatasets.length > 0 && (
          <Card className="mt-8 border-warning/50 bg-warning/5">
            <CardHeader>
              <CardTitle className="text-warning">Next Step: Run Data Ingestion</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground mb-4">
                Files have been uploaded to <code className="bg-muted px-2 py-1 rounded">/app/data/raw/</code>
              </p>
              <p className="text-sm text-muted-foreground mb-4">
                Run the ingestion script to load data into MongoDB and Neo4j:
              </p>
              <pre className="bg-muted p-4 rounded text-sm overflow-x-auto">
                cd /app{'\n'}
                python scripts/ingest_data.py
              </pre>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
};

export default DataUpload;
