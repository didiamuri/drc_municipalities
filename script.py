import json

# Key translation dictionary
TRANSLATION_MAP = {
    'nom': 'name',
    'provinces': 'states',
    'ville': 'city',
    'territoire': 'territory',
    'commune': 'municipality',
    'secteur': 'sector',
    'chefferie': 'chiefdom',
    'quartier': 'quarter',
    'groupement': 'grouping',
    'village': 'village',
    'code': 'code',
    'flag': 'flag',
    'type': 'type',
    'villes_territoires': 'cities_territories',
    'villes': 'cities',
    'territoires': 'territories',
    'communes': 'municipalities',
    'secteurs': 'sectors',
    'chefferies': 'chiefdoms',
    'quartiers': 'quarters',
    'groupements': 'groupings',
    'villages': 'villages'
}

def load_json_data(file_path):
    """Loads a JSON file and handles common errors."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: The file {file_path} was not found.")
    except json.JSONDecodeError:
        print(f"JSON decoding error in file: {file_path}")
    return None

def get_parent_oid(item, parent_key):
    """Extracts the ID of the parent reference object."""
    parent_obj = item.get(parent_key)
    if isinstance(parent_obj, dict) and '$oid' in parent_obj:
        return parent_obj['$oid']
    return None

def clean_and_translate_item(item):
    """Cleans up a dictionary, simplifies IDs, and translates keys."""
    if not isinstance(item, dict):
        return None
    
    cleaned_item = {}
    if '_id' in item and isinstance(item['_id'], dict) and '$oid' in item['_id']:
        cleaned_item['id'] = item['_id']['$oid']
    if '_ref' in item:
        cleaned_item['ref'] = item['_ref']

    for key, value in item.items():
        new_key = TRANSLATION_MAP.get(key, key)
        if key not in ['createdAt', 'updatedAt', '__v', '_id', '_ref', 'province', 'villeTerritoire', 'communeSecteurChefferie', 'quartierGroupement']:
            cleaned_item[new_key] = value
            
    return cleaned_item

def merge_villages_to_groupings(villages_data, quarters_groupings_data):
    """Merges villages into their parent groupings."""
    groupings_with_villages = {}
    for village in villages_data:
        parent_id = get_parent_oid(village, 'quartierGroupement')
        if parent_id:
            groupings_with_villages.setdefault(parent_id, []).append(clean_and_translate_item(village))
    
    parent_with_children = {}
    for item in quarters_groupings_data:
        parent_id = get_parent_oid(item, 'communeSecteurChefferie')
        if parent_id:
            cleaned_item = clean_and_translate_item(item)
            item_id = cleaned_item.get('id')
            
            parent_with_children.setdefault(parent_id, {'quarters': [], 'groupings': []})
            if cleaned_item.get('type') == 'QUARTIER':
                parent_with_children[parent_id]['quarters'].append(cleaned_item)
            elif cleaned_item.get('type') == 'GROUPEMENT':
                cleaned_item['villages'] = groupings_with_villages.get(item_id, [])
                parent_with_children[parent_id]['groupings'].append(cleaned_item)
    return parent_with_children

def merge_children_to_cities_territories(municipalities_sectors_chiefdoms_data, parent_with_children):
    """Merges municipalities, sectors, and chiefdoms into cities and territories."""
    cities_territories_with_children = {}
    for item in municipalities_sectors_chiefdoms_data:
        parent_id = get_parent_oid(item, 'villeTerritoire')
        if parent_id:
            cleaned_item = clean_and_translate_item(item)
            item_id = cleaned_item.get('id')
            children_of_item = parent_with_children.get(item_id, {})
            
            cities_territories_with_children.setdefault(parent_id, {'municipalities': [], 'sectors': [], 'chiefdoms': []})
            
            cleaned_item['quarters'] = children_of_item.get('quarters', [])
            cleaned_item['groupings'] = children_of_item.get('groupings', [])
            
            if cleaned_item.get('type') == 'COMMUNE':
                cities_territories_with_children[parent_id]['municipalities'].append(cleaned_item)
            elif cleaned_item.get('type') == 'SECTEUR':
                cities_territories_with_children[parent_id]['sectors'].append(cleaned_item)
            elif cleaned_item.get('type') == 'CHEFFERIE':
                cities_territories_with_children[parent_id]['chiefdoms'].append(cleaned_item)
    return cities_territories_with_children

def merge_cities_territories_to_states(cities_territories_data, cities_territories_with_children):
    """Merges cities and territories into their parent states."""
    states_with_children = {}
    for item in cities_territories_data:
        parent_id = get_parent_oid(item, 'province')
        if parent_id:
            cleaned_item = clean_and_translate_item(item)
            item_id = cleaned_item.get('id')
            children_of_item = cities_territories_with_children.get(item_id, {})

            states_with_children.setdefault(parent_id, {'cities': [], 'territories': []})
            
            cleaned_item['municipalities'] = children_of_item.get('municipalities', [])
            cleaned_item['sectors'] = children_of_item.get('sectors', [])
            cleaned_item['chiefdoms'] = children_of_item.get('chiefdoms', [])
            
            if cleaned_item.get('type') == 'VILLE':
                states_with_children[parent_id]['cities'].append(cleaned_item)
            elif cleaned_item.get('type') == 'TERRITOIRE':
                states_with_children[parent_id]['territories'].append(cleaned_item)
    return states_with_children

def merge_rdc_structure(countries_file, states_file, cities_territories_file, municipalities_sectors_chiefdoms_file, quarters_groupings_file, villages_file):
    """
    Builds a hierarchical structure of the RDC from separate JSON files.
    This is the main orchestrator function.
    """
    # Load all data
    countries_data = load_json_data(countries_file)
    states_data = load_json_data(states_file)
    cities_territories_data = load_json_data(cities_territories_file)
    municipalities_sectors_chiefdoms_data = load_json_data(municipalities_sectors_chiefdoms_file)
    quarters_groupings_data = load_json_data(quarters_groupings_file)
    villages_data = load_json_data(villages_file)

    if not all([countries_data, states_data, cities_territories_data, municipalities_sectors_chiefdoms_data, quarters_groupings_data, villages_data]):
        return None

    # Find the specific country (RDC) from the list of countries
    rdc_data = None
    for country in countries_data:
        if country.get('nom') == 'Congo-Kinshasa':
            rdc_data = country
            break
            
    if not rdc_data:
        print("Error: 'Congo-Kinshasa' not found in 'pays.json'")
        return None

    # Clean and translate the RDC country data
    final_structure = clean_and_translate_item(rdc_data)
    
    # Merge the hierarchy from the bottom up
    parent_with_children = merge_villages_to_groupings(villages_data, quarters_groupings_data)
    cities_territories_with_children = merge_children_to_cities_territories(municipalities_sectors_chiefdoms_data, parent_with_children)
    states_with_children = merge_cities_territories_to_states(cities_territories_data, cities_territories_with_children)
    
    # Finalize the state structure
    states_list = []
    for province in states_data:
        cleaned_state = clean_and_translate_item(province)
        state_id = cleaned_state.get('id')
        if state_id:
            children_of_state = states_with_children.get(state_id, {})
            cleaned_state['cities'] = children_of_state.get('cities', [])
            cleaned_state['territories'] = children_of_state.get('territories', [])
            states_list.append(cleaned_state)

    final_structure['states'] = states_list
    return final_structure

# Script execution
if __name__ == '__main__':
    rdc_municipalities = merge_rdc_structure(
        'pays.json',
        'provinces.json',
        'villeterritoires.json',
        'communesecteurchefferies.json',
        'quartiergroupements.json',
        'villages.json'
    )
    
    if rdc_municipalities:
        with open('drc_municipalities.json', 'w', encoding='utf-8') as f:
            json.dump(rdc_municipalities, f, ensure_ascii=False, indent=4)
        print("The file drc_municipalities.json’ has been successfully created.")