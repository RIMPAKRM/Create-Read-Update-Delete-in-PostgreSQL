from typing import Optional, List, Dict, Any
import psycopg2
from psycopg2 import pool, sql, extras
from contextlib import contextmanager

DB_CONFIG = {
    "user": "postgres",
    "password": "...",
    "host": "127.0.0.1",
    "port": 5432,
    "database": "test",
}

_pg_pool: Optional[pool.ThreadedConnectionPool] = None


def init_pool(minconn=1,maxconn=5):
    global _pg_pool
    if _pg_pool is None:
        _pg_pool=pool.ThreadedConnectionPool(minconn,maxconn,**DB_CONFIG)

def close_pool():
    global _pg_pool
    if _pg_pool:
        _pg_pool.closeall()
        _pg_pool=None

@contextmanager
def conn_cursor():
    global _pg_pool
    if _pg_pool is None:
        init_pool()
    conn=_pg_pool.getconn()
    cur=conn.cursor(cursor_factory=extras.RealDictCursor)
    try:
        yield conn,cur
        conn.commit()
    except:
        conn.rollback()
        raise
    finally:
        cur.close()
        _pg_pool.putconn(conn)

def ensure_schema():
    with conn_cursor() as (_,c):
        c.execute("CREATE TABLE IF NOT EXISTS users(id SERIAL PRIMARY KEY,username TEXT UNIQUE NOT NULL,email TEXT NOT NULL,bio TEXT,created_at TIMESTAMPTZ DEFAULT now())")

def create_user(username:str,email:str,bio:Optional[str]=None)->int:
    with conn_cursor() as (_,c):
        c.execute("INSERT INTO users(username,email,bio) VALUES(%s,%s,%s) RETURNING id",(username,email,bio))
        return int(c.fetchone()["id"])

def get_all_users(limit:int=100,offset:int=0)->List[Dict[str,Any]]:
    with conn_cursor() as (_,c):
        c.execute("SELECT id,username,email,bio,created_at FROM users ORDER BY id LIMIT %s OFFSET %s",(limit,offset))
        return c.fetchall()

def get_user_by_id(user_id:int)->Optional[Dict[str,Any]]:
    with conn_cursor() as (_,c):
        c.execute("SELECT id,username,email,bio,created_at FROM users WHERE id=%s",(user_id,))
        r=c.fetchone()
        return dict(r) if r else None

def update_user(user_id:int,username:Optional[str]=None,email:Optional[str]=None,bio:Optional[str]=None)->bool:
    fields={}
    if username is not None: fields["username"]=username
    if email is not None: fields["email"]=email
    if bio is not None: fields["bio"]=bio
    if not fields: return False
    with conn_cursor() as (_,c):
        parts=[]
        vals=[]
        for k,v in fields.items():
            parts.append(sql.SQL("{} = %s").format(sql.Identifier(k)))
            vals.append(v)
        vals.append(user_id)
        q=sql.SQL("UPDATE users SET ")+sql.SQL(", ").join(parts)+sql.SQL(" WHERE id = %s")
        c.execute(q,tuple(vals))
        return c.rowcount>0

def delete_user(user_id:int)->bool:
    with conn_cursor() as (_,c):
        c.execute("DELETE FROM users WHERE id=%s",(user_id,))
        return c.rowcount>0

if __name__=="__main__":
    init_pool()
    ensure_schema()
    uid=create_user("alice","alice@example.com","bio")
    print("created",uid)
    print("one",get_user_by_id(uid))
    print("all",get_all_users())
    update_user(uid,bio="x")
    delete_user(uid)
    close_pool()