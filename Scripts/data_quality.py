import boto3
import pandas as pd
import io
import os
from dotenv import load_dotenv
import logging

# Configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
load_dotenv()

def get_minio_client():
    """Crée la connexion à MinIO"""
    return boto3.client(
        's3',
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        region_name=os.getenv('AWS_REGION'),
        endpoint_url=os.getenv('S3_ENDPOINT_URL')
    )

def read_csv_from_minio(s3_client, bucket_name, s3_path):
    """Lit un fichier CSV directement depuis MinIO dans un DataFrame Pandas"""
    try:
        obj = s3_client.get_object(Bucket=bucket_name, Key=s3_path)
        df = pd.read_csv(io.BytesIO(obj['Body'].read()))
        return df
    except Exception as e:
        logger.error(f"Erreur de lecture pour {s3_path}: {str(e)}")
        return None

def run_data_quality_checks():
    s3_client = get_minio_client()
    bucket_name = os.getenv('S3_BUCKET_NAME')
    
    logger.info("=" * 70)
    logger.info("🕵️ DÉMARRAGE DES TESTS DE DATA QUALITY")
    logger.info("=" * 70)
    
    # Dictionnaire pour stocker les données propres
    clean_data = {}

    # ---------------------------------------------------------
    # TEST 1: Orders (Commandes)
    # ---------------------------------------------------------
    logger.info("Inspection de olist_orders_dataset.csv...")
    df_orders = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_orders_dataset.csv')
    
    if df_orders is not None:
        initial_count = len(df_orders)
        # Règle 1: Pas de doublons sur order_id
        df_orders = df_orders.drop_duplicates(subset=['order_id'])
        # Règle 2: Pas de valeurs nulles sur les dates critiques
        df_orders = df_orders.dropna(subset=['order_purchase_timestamp'])
        
        clean_data['orders'] = df_orders
        logger.info(f"✅ Orders: {initial_count} lignes brutes -> {len(df_orders)} lignes propres.")

    # ---------------------------------------------------------
    # TEST 2: Order Items (Lignes de commande)
    # ---------------------------------------------------------
    logger.info("Inspection de olist_order_items_dataset.csv...")
    df_items = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_order_items_dataset.csv')
    
    if df_items is not None:
        initial_count = len(df_items)
        # Règle 1: Le prix et le fret ne peuvent pas être négatifs
        df_quarantine_items = df_items[(df_items['price'] < 0) | (df_items['freight_value'] < 0)]
        df_items_clean = df_items[(df_items['price'] >= 0) & (df_items['freight_value'] >= 0)]
        
        # Sauvegarder les mauvaises lignes en quarantaine
        if not df_quarantine_items.empty:
            df_quarantine_items.to_csv('data_lake/quarantine/quarantine_items_negative_prices.csv', index=False)
            logger.warning(f"⚠️ {len(df_quarantine_items)} lignes avec prix négatifs mises en quarantaine !")
            
        clean_data['order_items'] = df_items_clean
        logger.info(f"✅ Order Items: {initial_count} lignes brutes -> {len(df_items_clean)} lignes propres.")

    # ---------------------------------------------------------
    # TEST 3: Products (Produits)
    # ---------------------------------------------------------
    logger.info("Inspection de olist_products_dataset.csv...")
    df_products = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_products_dataset.csv')
    
    if df_products is not None:
        initial_count = len(df_products)
        # Règle: La catégorie du produit ne doit pas être nulle
        df_products_clean = df_products.dropna(subset=['product_category_name'])
        
        clean_data['products'] = df_products_clean
        logger.info(f"✅ Products: {initial_count} lignes brutes -> {len(df_products_clean)} lignes propres.")

    logger.info("=" * 70)
    logger.info("✅ DATA QUALITY TERMINÉE")
    logger.info("=" * 70)
    
    return clean_data

if __name__ == "__main__":
    run_data_quality_checks()