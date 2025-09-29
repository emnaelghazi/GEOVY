from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
import tempfile
import zipfile
import os
import json
import geopandas as gpd
from typing import Optional
import logging
import xml.etree.ElementTree as ET
from validation import validate_geometries
from pydantic import BaseModel
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, LineString, Point
from shapely.validation import explain_validity
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union
import ollama
import networkx as nx
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor


app = FastAPI(
    title="GeoAI API",
    description="Backend for uploading and validating geospatial files (ZIP/shapefile, KML, GeoJSON)",
    version="1.0.0"
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ValidationConfig(BaseModel):
    enable_ai_validation: bool = True
    enable_self_healing: bool = True
    use_local_model: bool = False 
     
def extract_geometry_features(gdf: gpd.GeoDataFrame) -> tuple:
    """Extract numerical features from geometries for ML analysis"""
    features = []
    valid_geoms = []
    
    for geom in gdf.geometry:
        if geom is None or geom.is_empty or not geom.is_valid:
            continue
            
        try:
            feat = [
                geom.area,
                geom.length,
                0,  
                geom.convex_hull.area / geom.area if geom.area > 0 else 0,
                len(geom.interiors) if hasattr(geom, 'interiors') else 0
            ]
            
            if geom.geom_type == 'Point':
                feat[2] = 1
            elif geom.geom_type in ['LineString', 'LinearRing']:
                feat[2] = len(geom.coords)
            elif geom.geom_type == 'Polygon':
                feat[2] = len(geom.exterior.coords)
            elif geom.geom_type == 'MultiPolygon':
                feat[2] = sum(len(poly.exterior.coords) for poly in geom.geoms)
            
            features.append(feat)
            valid_geoms.append(geom)
        except Exception as e:
            logger.warning(f"Skipping geometry due to error: {str(e)}")
            continue
    
    return np.array(features), valid_geoms

def detect_geometry_anomalies(features: np.ndarray) -> dict:
    """Detect anomalies using Isolation Forest and LOF"""
    clf = IsolationForest(contamination=0.1, random_state=42)
    lof = LocalOutlierFactor(n_neighbors=min(20, len(features)-1))
    
    return {
        "global_outliers": clf.fit_predict(features),
        "local_outliers": lof.fit_predict(features)
    }

def analyze_topology(gdf: gpd.GeoDataFrame) -> dict:
    """Analyze topological relationships using graph theory"""
    G = nx.Graph()
    valid_geoms = []
    
    for geom in gdf.geometry:
        if geom is None or geom.is_empty or not geom.is_valid:
            continue
            
        try:
            if geom.geom_type == 'Polygon':
                coords = list(geom.exterior.coords)
                for j in range(len(coords)-1):
                    G.add_edge(coords[j], coords[j+1], weight=1, geom_idx=len(valid_geoms))
                valid_geoms.append(geom)
        except Exception as e:
            logger.warning(f"Skipping geometry in topology analysis: {str(e)}")
            continue
    
    if len(valid_geoms) == 0:
        return {
            "network_density": 0.0,
            "connectivity_components": 0,
            "avg_node_degree": 0.0
        }
    
    return {
        "network_density": float(nx.density(G)),
        "connectivity_components": nx.number_connected_components(G),
        "avg_node_degree": float(np.mean([d for n, d in G.degree()])) if G.number_of_nodes() > 0 else 0.0
    }

def enhanced_geometry_analysis(gdf: gpd.GeoDataFrame) -> dict:
    """Core ML-powered analysis pipeline"""
    valid_gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty & gdf.geometry.is_valid]
    
    if len(valid_gdf) == 0:
        return {
            "quality_metrics": {},
            "anomaly_detection": {},
            "topological_analysis": {},
            "risk_assessment": []
        }
    
    try:
        features, valid_geoms = extract_geometry_features(valid_gdf)
        anomalies = detect_geometry_anomalies(features)
        topology = analyze_topology(valid_gdf)
        
        quality_metrics = {
            'avg_area': float(np.mean(features[:,0])),
            'area_variance': float(np.var(features[:,0])),
            'compactness': float(np.mean(features[:,3])),
            'avg_vertices': float(np.mean(features[:,2])),
            'hole_count': float(np.mean(features[:,4]))
        }
        
        risk_assessment = []
        for i, score in enumerate(anomalies["global_outliers"]):
            if score == -1:
                geom = valid_geoms[i]
                risk_score = 0.6 + 0.4 * (features[i,0] > np.percentile(features[:,0], 75))
                
                risk_assessment.append({
                    'type': 'Geometry Anomaly',
                    'severity': float(risk_score),
                    'reason': f"Area outlier ({features[i,0]:.1f} vs avg {np.mean(features[:,0]):.1f})",
                    'index': i,
                    'geometry_type': geom.geom_type
                })
        
        return {
            "quality_metrics": quality_metrics,
            "anomaly_detection": {
            "global_outliers": int(np.sum(anomalies["global_outliers"] == -1)),
            "local_outliers": int(np.sum(anomalies["local_outliers"] == -1)),
             "outlier_indices": np.where(anomalies["global_outliers"] == -1)[0].tolist()
            },
            "topological_analysis": topology,
            "risk_assessment": risk_assessment
        }
        
    except Exception as e:
        logger.error(f"Enhanced analysis failed: {str(e)}")
        return {
            "quality_metrics": {},
            "anomaly_detection": {},
            "topological_analysis": {},
            "risk_assessment": []
        }

class GeometryRiskAssessment(BaseModel):
    issue_type: str
    severity: float  
    locations: list  
    description: str

def convert_numpy_types(obj):
    """Recursively convert numpy types to native Python types"""
    if isinstance(obj, np.generic):
        return obj.item()
    elif isinstance(obj, dict):
        return {k: convert_numpy_types(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [convert_numpy_types(v) for v in obj]
    return obj

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],  
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def find_shapefile_in_dir(directory: str) -> Optional[str]:
    """Recursively find first valid .shp file with all components"""
    for root, _, files in os.walk(directory):
        for file in files:
            if file.lower().endswith('.shp'):
                shp_path = os.path.join(root, file)
                base = os.path.splitext(shp_path)[0]
                if all(os.path.exists(f"{base}{ext}") for ext in ['.shp', '.shx', '.dbf']):
                    return shp_path
    return None

def process_geodataframe(gdf: gpd.GeoDataFrame) -> dict:
    """Convert any GeoDataFrame to display-ready GeoJSON"""
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty & gdf.geometry.is_valid]
    
    if len(gdf) == 0:
        raise ValueError("No valid geometries found")
    
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326", allow_override=True)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs("EPSG:4326")
    
    geojson = json.loads(gdf.to_json())
    return {
        "type": "FeatureCollection",
        "features": geojson["features"],
        "bbox": list(gdf.total_bounds),
        "properties": {
            "crs": "EPSG:4326",
            "feature_count": len(gdf),
            "geometry_types": list(gdf.geometry.type.unique())
        }
    }

def validate_kml(file_path: str) -> bool:
    """Ultra-tolerant KML validation"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        if '<Placemark>' not in content:
            return False
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            geometry_tags = [
                '{http://www.opengis.net/kml/2.2}Point',
                '{http://www.opengis.net/kml/2.2}LineString',
                '{http://www.opengis.net/kml/2.2}Polygon',
                'Point',
                'LineString', 
                'Polygon'
            ]
            for _, elem in ET.iterparse(file_path, events=('end',)):
                if elem.tag in geometry_tags:
                    return True   
        except ET.ParseError:
            return ('<coordinates>' in content and 
                   any(tag in content for tag in ['<Point>', '<LineString>', '<Polygon>']))
        return False
    except Exception as e:
        logger.error(f"KML validation error: {str(e)}")
        return False
    
def read_kml_safely(file_path: str) -> gpd.GeoDataFrame:
    """Maximum compatibility KML reader"""
    try:
        try:
            gdf = gpd.read_file(file_path, driver='KML')
            if len(gdf) > 0:
                return gdf
        except:
            pass
        
        try:
            gdf = gpd.read_file(file_path)
            if len(gdf) > 0:
                return gdf
        except:
            pass
        
        from fiona.drvsupport import supported_drivers
        supported_drivers['KML'] = 'rw'
        gdf = gpd.read_file(file_path, driver='KML')
        if len(gdf) == 0:
            raise ValueError("KML contains no readable features")
        return gdf
    except Exception as e:
        logger.error(f"KML read failed: {str(e)}")
        raise ValueError(f"Could not extract features from KML: {str(e)}")

def self_intersection_analysis(geom: BaseGeometry) -> list:
    """Find exact self-intersection points"""
    if geom.geom_type == 'LineString':
        graph = nx.Graph()
        points = list(geom.coords)
        for i in range(len(points)-1):
            graph.add_edge(points[i], points[i+1])
        
        intersections = []
        for edge1 in graph.edges():
            for edge2 in graph.edges():
                if edge1 == edge2:
                    continue
                line1 = LineString([edge1[0], edge1[1]])
                line2 = LineString([edge2[0], edge2[1]])
                if line1.intersects(line2):
                    pt = line1.intersection(line2)
                    if pt.geom_type == 'Point':
                        intersections.append([pt.x, pt.y])
        return intersections
    
    elif geom.geom_type in ['Polygon', 'MultiPolygon']:
        boundary = geom.boundary
        if boundary.geom_type == 'MultiLineString':
            lines = list(boundary.geoms)
        else:
            lines = [boundary]
        
        intersections = []
        for line in lines:
            intersections.extend(self_intersection_analysis(line))
        return intersections
    
    return []

def analyze_holes(geom: BaseGeometry) -> list:
    """Analyze polygon holes for topological issues"""
    issues = []
    if geom.geom_type == 'Polygon':
        for i, hole in enumerate(geom.interiors):
            if not LineString(hole).is_closed:
                issues.append({
                    "type": "unclosed_ring",
                    "hole_index": i,
                    "locations": list(hole.coords)
                })
            hole_poly = Polygon(hole)
            if not geom.contains(hole_poly):
                issues.append({
                    "type": "exterior_hole",
                    "hole_index": i,
                    "locations": list(hole.coords)
                })
    elif geom.geom_type == 'MultiPolygon':
        for poly in geom.geoms:
            issues.extend(analyze_holes(poly))
    return issues

def check_coordinate_precision(geom: BaseGeometry) -> list:
    """Check for excessive coordinate precision"""
    issues = []
    if geom.is_empty:
        return issues
    
    def check_coords(coords):
        for x, y, *rest in coords:
            if (abs(x) > 180 or abs(y) > 90 or 
                len(str(x).split('.')[-1]) > 10 or 
                len(str(y).split('.')[-1]) > 10):
                issues.append({
                    "type": "coordinate_anomaly",
                    "location": [x, y],
                    "issue": "Excessive precision or invalid coordinate range"
                })
    
    if geom.geom_type == 'Point':
        check_coords([geom.coords[0]])
    elif geom.geom_type in ['LineString', 'LinearRing']:
        check_coords(geom.coords)
    elif geom.geom_type == 'Polygon':
        check_coords(geom.exterior.coords)
        for interior in geom.interiors:
            check_coords(interior.coords)
    elif geom.geom_type == 'MultiPolygon':
        for poly in geom.geoms:
            issues.extend(check_coordinate_precision(poly))
    
    return issues

def analyze_global_topology(gdf: gpd.GeoDataFrame) -> list:
    """Analyze relationships between features with robust error handling"""
    issues = []
    valid_gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty & gdf.geometry.is_valid]
    if len(valid_gdf) == 0:
        return issues

    try:
        for idx, row in valid_gdf.iterrows():
            try:
                geom = row.geometry
                
                overlaps = valid_gdf[valid_gdf.index != idx]
                overlaps = overlaps[overlaps.geometry.intersects(geom)]
                
                if len(overlaps) == 0:
                    continue
                    
                overlap_percents = overlaps.geometry.apply(
                    lambda g: g.intersection(geom).area / geom.area
                )
                
                significant_overlaps = overlap_percents[overlap_percents > 0.1]
                
                if len(significant_overlaps) > 0:
                    avg_overlap = significant_overlaps.mean()
                    issues.append({
                        "type": "feature_overlap",
                        "feature_index": idx,
                        "overlap_percentage": float(avg_overlap),
                        "locations": list(geom.representative_point().coords)[0]
                    })
                    
            except Exception as e:
                logger.warning(f"Skipping overlap analysis for feature {idx}: {str(e)}")
                continue

        if all(t in ['Polygon', 'MultiPolygon'] for t in valid_gdf.geometry.type):
            try:
                union = unary_union(valid_gdf.geometry)
                if hasattr(union, 'geoms'):  # MultiPolygon case
                    for poly in union.geoms:
                        if hasattr(poly, 'interiors') and len(poly.interiors) > 0:
                            issues.append({
                                "type": "potential_gap",
                                "description": "Gap between polygons detected",
                                "locations": list(poly.representative_point().coords)[0]
                            })
            except Exception as e:
                logger.error(f"Gap detection failed: {str(e)}")

    except Exception as e:
        logger.error(f"Global topology analysis failed: {str(e)}")
    
    return issues

def gnn_validation(gdf: gpd.GeoDataFrame) -> dict:
    """Advanced geometry analysis with risk assessment"""
    results = {
        "topological_issues": [],
        "coordinate_issues": [],
        "risk_assessment": []
    }
    
    for idx, geom in enumerate(gdf.geometry):
        if geom is None:
            continue
            
        try:
            if not geom.is_valid:
                validity_reason = explain_validity(geom)
                
                if "self-intersection" in validity_reason.lower():
                    intersections = self_intersection_analysis(geom)
                    if intersections:  
                        results["topological_issues"].append({
                            "type": "self_intersection",
                            "count": len(intersections),
                            "locations": intersections
                        })
                        results["risk_assessment"].append({
                            "issue_type": "Self-intersection",
                            "severity": min(1.0, len(intersections) * 0.5),
                            "locations": intersections,
                            "description": f"Geometry self-intersects at {len(intersections)} points",
                            "index": idx
                        })
                
                if geom.geom_type in ['Polygon', 'MultiPolygon']:
                    hole_issues = analyze_holes(geom)
                    if hole_issues:
                        results["topological_issues"].extend(hole_issues)
                        results["risk_assessment"].append({
                            "issue_type": "Invalid holes",
                            "severity": 0.7,
                            "locations": hole_issues[0]['locations'],
                            "description": "Polygon contains invalid holes",
                            "index": idx
                        })
                
                precision_issues = check_coordinate_precision(geom)
                if precision_issues:
                    results["coordinate_issues"].extend(precision_issues)
                    results["risk_assessment"].append({
                        "issue_type": "Low precision coordinates",
                        "severity": 0.4,
                        "locations": precision_issues[0]['locations'],
                        "description": "Coordinates with excessive decimal places",
                        "index": idx
                    })
        except Exception as e:
            logger.warning(f"Skipping geometry validation for feature {idx}: {str(e)}")
            continue
    
    global_issues = analyze_global_topology(gdf)
    results["topological_issues"].extend(global_issues)
    
    summary = {
        "self_intersections": sum(1 for issue in results["topological_issues"] 
                                if issue["type"] == "self_intersection"),
        "non_closed_rings": sum(1 for issue in results["topological_issues"] 
                              if issue["type"] == "unclosed_ring"),
        "coordinate_anomalies": len(results["coordinate_issues"]),
        "top_risks": sorted(results["risk_assessment"], 
                          key=lambda x: x["severity"], 
                          reverse=True)[:5]
    }
    
    return summary
        
   
def llm_repair_suggestions(validation_results: dict) -> str:
    try:
        def convert_types(obj):
            if isinstance(obj, np.integer):
                return int(obj)
            elif isinstance(obj, np.floating):
                return float(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {k: convert_types(v) for k, v in obj.items()}
            elif isinstance(obj, (list, tuple)):
                return [convert_types(item) for item in obj]
            return obj

        serializable_results = convert_types(validation_results)
        response = ollama.generate(
            model='llama3',
            prompt=f"""
            [CONTEXT] You're a GIS expert analyzing geometry validation errors.
            Provide detailed repair steps for these issues in markdown format:
            
            [ISSUES]
            {json.dumps(serializable_results, indent=2)}
            
            [INSTRUCTIONS]
            1. Organize by problem type
            2. For each issue provide:
               - Problem description
               - Recommended tools (QGIS/PostGIS/Python)
               - Step-by-step fixes
            3. Use bullet points
            4. Keep technical but clear
            """
        )
        return response["response"]
    
    except Exception as e:
        logger.error(f"LLM repair failed: {str(e)}")
        return "## Repair Suggestions\nCould not generate repair suggestions due to an error."

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, file.filename)
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)
                logger.info(f"Saved {len(content)} bytes to {file_path}")

            if file.filename.lower().endswith('.kml'):
                if not validate_kml(file_path):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid KML: File must contain at least one Placemark with Point, LineString, or Polygon"
                    )
                
                try:
                    gdf = read_kml_safely(file_path)
                    gdf = gdf[~gdf.geometry.isna()]
                    if len(gdf) == 0:
                        raise HTTPException(
                            status_code=400,
                            detail="KML contains no displayable features after cleaning"
                        )
                        
                    if 'Description' in gdf.columns:
                        gdf['description'] = gdf['Description'].astype(str)
                except Exception as e:
                    raise HTTPException(status_code=400, detail=str(e))
            
            elif file.filename.lower().endswith('.zip'):
                if not zipfile.is_zipfile(file_path):
                    raise HTTPException(400, "Invalid ZIP file")
                
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(tmp_dir)
                
                shp_path = find_shapefile_in_dir(tmp_dir)
                if not shp_path:
                    raise HTTPException(400, "ZIP must contain valid .shp with .shx and .dbf")
                gdf = gpd.read_file(shp_path)
            
            elif file.filename.lower().endswith(('.geojson', '.json')):
                gdf = gpd.read_file(file_path)
            
            else:
                raise HTTPException(400, "Supported formats: ZIP (shapefile), KML, GeoJSON")

            result = process_geodataframe(gdf)

            logger.info(f"Processed {result['properties']['feature_count']} features")
            metadata = {
                "file_name": file.filename,
                "geometry_type": gdf.geom_type.unique().tolist(),
                "crs": gdf.crs.to_string() if gdf.crs else "Unknown",
                "feature_count": len(gdf),
                "bounds": gdf.total_bounds.tolist(),
                "columns": gdf.columns.tolist()
            }

            validation_results = validate_geometries(gdf)
            null_geometries = [
                {
                    "type": "Feature",
                    "geometry": None,
                    "properties": {
                        "index": idx,
                        "validity_reason": "Null geometry",
                        "feature_type": "Null",
                        "error_type": "null_geometry"
                    }
                }
                for idx, row in gdf[gdf.geometry.isnull()].iterrows()
            ]

            return {
                "geojson": result,
                "metadata": convert_numpy_types({
                    "file_name": file.filename,
                    "geometry_type": [str(t) for t in gdf.geom_type.unique()],
                    "crs": str(gdf.crs),
                    "feature_count": len(gdf),
                    "bounds": gdf.total_bounds.tolist(),
                    "columns": gdf.columns.tolist(),
                }),
                "validation": convert_numpy_types({
                    "null_geometry_count": validation_results.get("null_geometry_count", 0),
                    "invalid_geometry_count": validation_results.get("invalid_geometry_count", 0),
                    "self_intersection_count": validation_results.get("self_intersection_count", 0),
                    "null_geometries": null_geometries,
                    "invalid_features": validation_results.get("invalid_features", []),
                    "self_intersecting_features": validation_results.get("self_intersecting_features", []),
                    "validity_summary": validation_results.get("validity_summary", [])
                })
            }

    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(500, f"Processing error: {str(e)}")

@app.post("/analyze")
async def advanced_analysis(file: UploadFile = File(...), config: ValidationConfig = Depends()):
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = os.path.join(tmp_dir, file.filename)
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)

            if file.filename.lower().endswith('.kml'):
                if not validate_kml(file_path):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid KML: File must contain at least one Placemark with geometry"
                    )
                gdf = read_kml_safely(file_path)
            elif file.filename.lower().endswith('.zip'):
                if not zipfile.is_zipfile(file_path):
                    raise HTTPException(400, "Invalid ZIP file")
                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    zip_ref.extractall(tmp_dir)
                shp_path = find_shapefile_in_dir(tmp_dir)
                if not shp_path:
                    raise HTTPException(400, "ZIP must contain valid .shp with .shx and .dbf")
                gdf = gpd.read_file(shp_path)
            elif file.filename.lower().endswith(('.geojson', '.json')):
                gdf = gpd.read_file(file_path)
            else:
                raise HTTPException(400, "Supported formats: ZIP (shapefile), KML, GeoJSON")

            basic_results = validate_geometries(gdf)
            null_geometries = [
            {
                "type": "Feature",
                "geometry": None,
                "properties": {
                    "index": idx,
                    "validity_reason": "Null geometry",
                    "feature_type": "Null",
                    "error_type": "null_geometry"
                }
            }
            for idx, row in gdf[gdf.geometry.isnull()].iterrows()
        ]
            
            ai_results = {}
            if config.enable_ai_validation:
                ml_results = enhanced_geometry_analysis(gdf)
                gnn_results = gnn_validation(gdf)
                
                repair_suggestions = None
                if config.enable_self_healing:
                    try:
                        repair_suggestions = llm_repair_suggestions({
                            "basic": basic_results,
                            "ml": ml_results,
                            "gnn": gnn_results
                        })
                    except Exception as e:
                        logger.error(f"LLM suggestions failed: {str(e)}")
                        repair_suggestions = "Could not generate repair suggestions"

                ai_results = {
                    "quality_metrics": ml_results.get("quality_metrics", {}),
                    "anomaly_detection": ml_results.get("anomaly_detection", {}),
                    "topological_analysis": {
                        **ml_results.get("topological_analysis", {}),
                        **gnn_results
                    },
                    "risk_assessment": ml_results.get("risk_assessment", []),
                    "llm_repair_suggestions": repair_suggestions
                }

            response = {
                "basic": convert_numpy_types({
                    **basic_results,
                    "null_geometries":null_geometries,
                    "invalid_features": basic_results.get("invalid_features", []),
                    "self_intersecting_features": basic_results.get("self_intersecting_features", [])
                }),
                "ai": convert_numpy_types(ai_results),
                "metadata": convert_numpy_types({
                    "file_name": file.filename,
                    "feature_count": len(gdf),
                    "crs": str(gdf.crs),
                    "bounds": gdf.total_bounds.tolist(),
                    "columns": gdf.columns.tolist(),
                    "geometry_types": gdf.geometry.geom_type.unique().tolist()
                }),
                "geojson": json.loads(gdf.to_json())
            }

            return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis failed: {str(e)}", exc_info=True)
        raise HTTPException(500, f"Analysis error: {str(e)}")