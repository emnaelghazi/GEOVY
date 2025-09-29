import pandas as pd
import numpy as np
from shapely.validation import explain_validity
from shapely.geometry.base import BaseGeometry
from shapely.geometry import mapping
from geojson import Feature, FeatureCollection

def validate_geometries(gdf):
    """
    Perform comprehensive geometry validation checks on a GeoDataFrame.
    Returns a dictionary with detailed error features including geometries.
    """
    results = {
        'crs': str(gdf.crs) if gdf.crs else "undefined",
        'geometry_type_counts': gdf.geometry.geom_type.value_counts().to_dict(),
        'feature_count': len(gdf),
        'null_geometry_count': 0,
        'empty_geometry_count': 0,
        'invalid_geometry_count': 0,
        'self_intersection_count': 0,
        'duplicated_geometry_count': 0,
        'out_of_bounds_coords_count': 0,
        'invalid_features': [],
        'self_intersecting_features': [],
        'validity_summary': []
    }

    gdf = gdf.copy()
    gdf['is_valid'] = gdf.geometry.is_valid
    gdf['validity_reason'] = gdf.geometry.apply(
        lambda g: explain_validity(g) if isinstance(g, BaseGeometry) else "Null geometry"
    )
    

    nulls = gdf[gdf.geometry.isnull()]
    results['null_geometry_count'] = len(nulls)
    # Add this after the null geometry count
    results['null_geometries'] = []
    for idx, row in nulls.iterrows():
      results['null_geometries'].append(
        Feature(
            geometry=None,
            properties={
                'index': idx,
                'validity_reason': 'Null geometry',
                'feature_type': 'None',
                'error_type': 'null_geometry'
            }
        )
      )
    
    empties = gdf[gdf.geometry.apply(lambda g: isinstance(g, BaseGeometry) and g.is_empty)]
    results['empty_geometry_count'] = len(empties)

    invalids = gdf[~gdf['is_valid']]
    results['invalid_geometry_count'] = len(invalids)
    
    for idx, row in invalids.iterrows():
      if isinstance(row.geometry, BaseGeometry):
        results['invalid_features'].append(
            Feature(
                geometry=mapping(row.geometry),
                properties={
                    'index': idx,
                    'validity_reason': row['validity_reason'],
                    'feature_type': row.geometry.geom_type,
                    'error_type': 'invalid_geometry'
                }
            )
        )
    
    gdf['has_self_intersection'] = gdf['validity_reason'].str.contains("Self-intersection", na=False)
    results['self_intersection_count'] = int(gdf['has_self_intersection'].sum())
    
    self_intersecting = gdf[gdf['has_self_intersection']]
    for idx, row in self_intersecting.iterrows():
        if isinstance(row.geometry, BaseGeometry):
            results['self_intersecting_features'].append(
                Feature(
                    geometry=mapping(row.geometry),
                    properties={
                        'index': idx,
                        'validity_reason': row['validity_reason'],
                        'feature_type': row.geometry.geom_type,
                        'error_type': 'self_intersecting_features'

                    }
                )
            )

    results['validity_summary'] = gdf[['validity_reason']].to_dict(orient='records')

    results['duplicated_geometry_count'] = gdf.duplicated(subset='geometry').sum()

    def coord_out_of_bounds(geom):
        try:
            if not isinstance(geom, BaseGeometry) or geom.is_empty:
                return False
            coords = []
            if hasattr(geom, 'exterior'):
                coords.extend(geom.exterior.coords)
                for interior in geom.interiors:
                    coords.extend(interior.coords)
            elif hasattr(geom, 'coords'):
                coords.extend(geom.coords)
            for x, y in coords:
                if not (-180 <= x <= 180 and -90 <= y <= 90):
                    return True
        except:
            pass
        return False

    out_of_bounds = gdf.geometry.apply(coord_out_of_bounds)
    results['out_of_bounds_coords_count'] = int(out_of_bounds.sum())

    try:
        bounds = gdf.total_bounds  
        results['bounding_box'] = {
            "min_lon": bounds[0],
            "min_lat": bounds[1],
            "max_lon": bounds[2],
            "max_lat": bounds[3],
        }
    except Exception as e:
        results['bounding_box'] = "Error: " + str(e)

    return results