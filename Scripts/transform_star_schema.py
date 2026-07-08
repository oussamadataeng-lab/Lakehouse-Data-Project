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
    return boto3.client(
        's3',
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        region_name=os.getenv('AWS_REGION'),
        endpoint_url=os.getenv('S3_ENDPOINT_URL')
    )

def read_csv_from_minio(s3_client, bucket_name, s3_path):
    try:
        obj = s3_client.get_object(Bucket=bucket_name, Key=s3_path)
        return pd.read_csv(io.BytesIO(obj['Body'].read()))
    except Exception as e:
        logger.error(f"Erreur lecture {s3_path}: {str(e)}")
        return None

def build_star_schema():
    s3_client = get_minio_client()
    bucket_name = os.getenv('S3_BUCKET_NAME')
    
    logger.info("=" * 70)
    logger.info("🏗️ CONSTRUCTION DU STAR SCHEMA")
    logger.info("=" * 70)
    
    # ---------------------------------------------------------
    # 1. LECTURE DES DONNÉES DEPUIS MINIO
    # ---------------------------------------------------------
    logger.info("📥 Lecture des données brutes depuis le Data Lake...")
    df_customers = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_customers_dataset.csv')
    df_orders = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_orders_dataset.csv')
    df_items = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_order_items_dataset.csv')
    df_products = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_products_dataset.csv')
    df_sellers = read_csv_from_minio(s3_client, bucket_name, 'raw-data/olist_sellers_dataset.csv')
    df_translation = read_csv_from_minio(s3_client, bucket_name, 'raw-data/product_category_name_translation.csv')

    # ---------------------------------------------------------
    # 2. CRÉATION DES DIMENSIONS (DIM_)
    # ---------------------------------------------------------
    logger.info("🧱 Construction des Tables de Dimension...")

    # DIM_CUSTOMERS
    dim_customers = df_customers[['customer_id', 'customer_city', 'customer_state']].drop_duplicates()
    logger.info(f"✅ DIM_CUSTOMERS créée: {len(dim_customers)} lignes")

    # DIM_SELLERS
    dim_sellers = df_sellers[['seller_id', 'seller_city', 'seller_state']].drop_duplicates()
    logger.info(f"✅ DIM_SELLERS créée: {len(dim_sellers)} lignes")

    # DIM_PRODUCTS (On joint avec la traduction pour avoir les catégories en anglais)
    dim_products = pd.merge(df_products, df_translation, on='product_category_name', how='left')
    dim_products = dim_products[['product_id', 'product_category_name_english', 'product_weight_g']].drop_duplicates()
    dim_products = dim_products.dropna(subset=['product_category_name_english']) # Data Quality !
    logger.info(f"✅ DIM_PRODUCTS créée: {len(dim_products)} lignes")

    # DIM_DATE (On génère une table de dates à partir des commandes)
    df_orders['order_purchase_timestamp'] = pd.to_datetime(df_orders['order_purchase_timestamp'])
    dates = df_orders[['order_purchase_timestamp']].drop_duplicates()
    dates['date_id'] = dates['order_purchase_timestamp'].dt.strftime('%Y%m%d') # Clé : 20180101
    dates['year'] = dates['order_purchase_timestamp'].dt.year
    dates['month'] = dates['order_purchase_timestamp'].dt.month
    dates['day'] = dates['order_purchase_timestamp'].dt.day
    dim_date = dates.rename(columns={'order_purchase_timestamp': 'full_date'})
    logger.info(f"✅ DIM_DATE créée: {len(dim_date)} lignes")

    # ---------------------------------------------------------
    # 3. CRÉATION DE LA TABLE DE FAIT (FACT_SALES)
    # ---------------------------------------------------------
    logger.info("💰 Construction de la Table de Fait (FACT_SALES)...")
    
    # On part des items (les lignes de vente)
    fact_sales = df_items[['order_id', 'product_id', 'seller_id', 'price', 'freight_value']].copy()
    
    # On joint avec orders pour avoir le client et la date
    df_orders_lite = df_orders[['order_id', 'customer_id', 'order_purchase_timestamp']]
    fact_sales = pd.merge(fact_sales, df_orders_lite, on='order_id', how='inner')
    
    # Ajouter le date_id
    fact_sales['order_purchase_timestamp'] = pd.to_datetime(fact_sales['order_purchase_timestamp'])
    fact_sales['date_id'] = fact_sales['order_purchase_timestamp'].dt.strftime('%Y%m%d')
    
    # Sélectionner les colonnes finales pour la table de fait
    fact_sales = fact_sales[['order_id', 'customer_id', 'product_id', 'seller_id', 'date_id', 'price', 'freight_value']]
    
    # Calculer le revenu total (Prix + Fret)
    fact_sales['total_revenue'] = fact_sales['price'] + fact_sales['freight_value']
    
    logger.info(f"✅ FACT_SALES créée: {len(fact_sales)} lignes")

    # ---------------------------------------------------------
    # 4. SAUVEGARDE LOCALE (Avant de charger dans SQLite)
    # ---------------------------------------------------------
    logger.info("💾 Sauvegarde des tables transformées...")
    
    dim_customers.to_csv('data_warehouse/processed/dim_customers.csv', index=False, encoding='utf-8')
    dim_sellers.to_csv('data_warehouse/processed/dim_sellers.csv', index=False, encoding='utf-8')
    dim_products.to_csv('data_warehouse/processed/dim_products.csv', index=False, encoding='utf-8')
    dim_date.to_csv('data_warehouse/processed/dim_date.csv', index=False, encoding='utf-8')
    fact_sales.to_csv('data_warehouse/processed/fact_sales.csv', index=False, encoding='utf-8')
    
    logger.info("=" * 70)
    logger.info("✅ STAR SCHEMA TERMINÉ ET SAUVEGARDÉ")
    logger.info("=" * 70)

if __name__ == "__main__":
    build_star_schema()