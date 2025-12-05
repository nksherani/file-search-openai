# MongoDB Setup Guide

This guide shows you how to use MongoDB instead of Azure Cosmos DB for metadata storage.

## Why Choose MongoDB?

### Advantages over Cosmos DB:
- ✅ **Cheaper**: Free tier (512 MB) vs Cosmos DB $24/month minimum
- ✅ **Simpler**: More familiar API for many developers
- ✅ **Flexible**: Can run locally, on MongoDB Atlas, or self-hosted
- ✅ **Better tooling**: MongoDB Compass, robust CLI tools
- ✅ **Open source**: Not locked into Azure ecosystem

### When to Use Cosmos DB Instead:
- Need global distribution (multiple regions)
- Need guaranteed low latency worldwide
- Already heavily invested in Azure
- Need 99.999% SLA

## Quick Start

### Option 1: MongoDB Atlas (Cloud - Recommended)

**1. Create Free MongoDB Atlas Account**
- Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas)
- Sign up for free
- Create a new cluster (M0 free tier)

**2. Get Connection String**
- In Atlas dashboard, click "Connect"
- Choose "Connect your application"
- Copy the connection string
- Replace `<password>` with your database password

**3. Configure Your App**

Update `backend/.env`:
```env
# Enable MongoDB
USE_MONGODB=true

# MongoDB Atlas connection string
MONGODB_CONNECTION_STRING=mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority

# Database and collection names
MONGODB_DATABASE_NAME=file-search-db
MONGODB_COLLECTION_NAME=files
```

**4. Whitelist Your IP**
- In Atlas, go to "Network Access"
- Click "Add IP Address"
- Add your IP or use "Allow Access from Anywhere" (for development)

**5. Start Your App**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

### Option 2: Local MongoDB

**1. Install MongoDB**

**macOS:**
```bash
brew tap mongodb/brew
brew install mongodb-community
brew services start mongodb-community
```

**Windows:**
- Download from [MongoDB Download Center](https://www.mongodb.com/try/download/community)
- Run installer
- Start MongoDB service

**Linux (Ubuntu):**
```bash
wget -qO - https://www.mongodb.org/static/pgp/server-7.0.asc | sudo apt-key add -
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list
sudo apt-get update
sudo apt-get install -y mongodb-org
sudo systemctl start mongod
```

**2. Configure Your App**

Update `backend/.env`:
```env
USE_MONGODB=true
MONGODB_CONNECTION_STRING=mongodb://localhost:27017/
MONGODB_DATABASE_NAME=file-search-db
MONGODB_COLLECTION_NAME=files
```

**3. Start Your App**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

### Option 3: Docker MongoDB

**1. Run MongoDB Container**
```bash
docker run -d \
  --name mongodb \
  -p 27017:27017 \
  -e MONGO_INITDB_ROOT_USERNAME=admin \
  -e MONGO_INITDB_ROOT_PASSWORD=password \
  mongo:latest
```

**2. Configure Your App**

Update `backend/.env`:
```env
USE_MONGODB=true
MONGODB_CONNECTION_STRING=mongodb://admin:password@localhost:27017/
MONGODB_DATABASE_NAME=file-search-db
MONGODB_COLLECTION_NAME=files
```

## Configuration Options

### Environment Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `USE_MONGODB` | Enable MongoDB instead of Cosmos DB | `true` or `false` |
| `MONGODB_CONNECTION_STRING` | MongoDB connection string | `mongodb://localhost:27017/` |
| `MONGODB_DATABASE_NAME` | Database name | `file-search-db` |
| `MONGODB_COLLECTION_NAME` | Collection name for file metadata | `files` |

### Connection String Formats

**Local MongoDB:**
```
mongodb://localhost:27017/
```

**With Authentication:**
```
mongodb://username:password@localhost:27017/
```

**MongoDB Atlas:**
```
mongodb+srv://username:password@cluster.mongodb.net/?retryWrites=true&w=majority
```

**Replica Set:**
```
mongodb://host1:27017,host2:27017,host3:27017/?replicaSet=myReplicaSet
```

## Verify Setup

### Test Your Connection

Create `test_mongodb.py`:
```python
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
import os

load_dotenv()

async def test_mongodb():
    try:
        # Connect to MongoDB
        client = AsyncIOMotorClient(os.getenv("MONGODB_CONNECTION_STRING"))
        db = client[os.getenv("MONGODB_DATABASE_NAME")]
        collection = db[os.getenv("MONGODB_COLLECTION_NAME")]
        
        # Test insert
        test_doc = {"test": "data", "timestamp": "2025-12-05"}
        result = await collection.insert_one(test_doc)
        print(f"✅ MongoDB connected successfully!")
        print(f"   Inserted document ID: {result.inserted_id}")
        
        # Test find
        found = await collection.find_one({"_id": result.inserted_id})
        print(f"   Retrieved document: {found}")
        
        # Clean up
        await collection.delete_one({"_id": result.inserted_id})
        print(f"   Test document cleaned up")
        
        client.close()
    except Exception as e:
        print(f"❌ MongoDB error: {e}")

if __name__ == "__main__":
    asyncio.run(test_mongodb())
```

Run the test:
```bash
python test_mongodb.py
```

## MongoDB Tools

### MongoDB Compass (GUI)

**Install:**
- Download from [MongoDB Compass](https://www.mongodb.com/products/compass)
- Connect using your connection string
- Browse and query your data visually

### MongoDB Shell

**Connect:**
```bash
# Local
mongosh

# Remote
mongosh "mongodb+srv://cluster.mongodb.net/" --username username
```

**Common Commands:**
```javascript
// Show databases
show dbs

// Use database
use file-search-db

// Show collections
show collections

// Find all files
db.files.find()

// Count files
db.files.countDocuments()

// Find specific file
db.files.findOne({id: "your-file-id"})

// Delete file
db.files.deleteOne({id: "your-file-id"})
```

## Indexes

The MongoDB service automatically creates these indexes:

```javascript
db.files.createIndex({ "id": 1 }, { unique: true })
db.files.createIndex({ "upload_date": -1 })
db.files.createIndex({ "user_id": 1 })
```

### Verify Indexes:
```bash
mongosh
> use file-search-db
> db.files.getIndexes()
```

## Migration from Cosmos DB to MongoDB

If you're migrating from Cosmos DB:

**1. Export from Cosmos DB:**
```bash
# Using Azure Data Studio or portal export
```

**2. Import to MongoDB:**
```bash
mongoimport \
  --uri "mongodb://localhost:27017/" \
  --db file-search-db \
  --collection files \
  --file cosmos_export.json \
  --jsonArray
```

**3. Update Configuration:**
```env
USE_MONGODB=true
MONGODB_CONNECTION_STRING=mongodb://localhost:27017/
```

## Production Deployment

### MongoDB Atlas Production Setup

**1. Create Production Cluster**
- Choose appropriate tier (M10+ for production)
- Enable backups
- Configure alerts

**2. Security Hardening**
```env
# Use strong password
MONGODB_CONNECTION_STRING=mongodb+srv://prod_user:strong_password@production-cluster.mongodb.net/?retryWrites=true&w=majority

# Enable TLS
MONGODB_CONNECTION_STRING=mongodb+srv://...?tls=true&tlsAllowInvalidCertificates=false
```

**3. Network Security**
- Use private endpoints (VPC peering)
- Whitelist only application IPs
- Enable MongoDB's IP Access List

**4. Monitoring**
- Enable MongoDB Atlas monitoring
- Set up alerts for slow queries
- Monitor connection pool usage

### Self-Hosted MongoDB Production

**1. Use Replica Set (Minimum 3 nodes)**
```bash
# Initialize replica set
rs.initiate({
  _id: "myReplicaSet",
  members: [
    { _id: 0, host: "host1:27017" },
    { _id: 1, host: "host2:27017" },
    { _id: 2, host: "host3:27017" }
  ]
})
```

**2. Enable Authentication**
```bash
# Create admin user
use admin
db.createUser({
  user: "admin",
  pwd: "strong_password",
  roles: ["root"]
})
```

**3. Configure Backups**
```bash
# Using mongodump
mongodump \
  --uri="mongodb://admin:password@localhost:27017/" \
  --out=/backup/$(date +%Y%m%d)
```

## Cost Comparison

### MongoDB Atlas (Free Tier)
- **Storage**: 512 MB free
- **RAM**: 512 MB free
- **Cost**: $0/month
- **Limitations**: Single region, shared instance

### MongoDB Atlas (M10 - Production)
- **Storage**: 10 GB
- **RAM**: 2 GB
- **Cost**: $57/month
- **Features**: Auto-scaling, backups, monitoring

### Azure Cosmos DB
- **Minimum**: 400 RU/s
- **Cost**: $24/month minimum
- **Features**: Global distribution, multi-region

### Self-Hosted MongoDB
- **Infrastructure**: $5-50/month (VPS)
- **Management**: Your time
- **Backups**: DIY

## Troubleshooting

### Connection Timeout
```bash
# Check if MongoDB is running
mongosh --eval "db.serverStatus()"

# Check network access
telnet your-cluster.mongodb.net 27017
```

### Authentication Failed
- Verify username and password
- Check if user exists in correct database
- URL encode special characters in password

### Slow Queries
```javascript
// Enable profiler
db.setProfilingLevel(2)

// View slow queries
db.system.profile.find({millis: {$gt: 100}})
```

## Best Practices

1. **Use Connection Pooling** (already configured in motor)
2. **Create Indexes** for frequently queried fields
3. **Enable Replica Set** for production
4. **Regular Backups** (automated in Atlas)
5. **Monitor Performance** using Atlas dashboard
6. **Limit Field Sizes** (file metadata should be small)

## Support

- **MongoDB Documentation**: https://docs.mongodb.com/
- **MongoDB Community**: https://community.mongodb.com/
- **Stack Overflow**: [mongodb] tag

## Summary

**For Development:**
```env
USE_MONGODB=true
MONGODB_CONNECTION_STRING=mongodb://localhost:27017/
```

**For Production (MongoDB Atlas):**
```env
USE_MONGODB=true
MONGODB_CONNECTION_STRING=mongodb+srv://user:pass@cluster.mongodb.net/?retryWrites=true&w=majority
```

**Switch Back to Cosmos DB:**
```env
USE_MONGODB=false
AZURE_COSMOS_ENDPOINT=https://...
AZURE_COSMOS_KEY=...
```

The app automatically uses whichever database you configure! 🚀

