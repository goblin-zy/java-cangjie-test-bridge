"""Verified read-only access to existing material, compiler and expression facts."""
from pathlib import Path
import json
from static_context_model import StaticMaterialView
from static_delivery import verify_evidence
from framework_identity import FrameworkLibraries
from agent_context.expression_facts import read_expressions,hashfile


class EvidenceView:
    def __init__(self,root):
        self.root=Path(root).resolve();self.material=StaticMaterialView(root)
        try:
            self.evidenceStatus=verify_evidence(self.material)
            self.manifest=self.material.manifest;self.db=self.material.db
            self.files=self.material.files;self.environments=self.material.environments
            self.libraries=FrameworkLibraries(self.environments,self.root)
            self.symbols={r['id']:{**dict(r),'detail':json.loads(r['payload'])} for r in self.db.execute('SELECT * FROM symbols WHERE external=0')}
            # Check all frozen source bytes, including inheritance support files.
            for path,expected in self.manifest['sourceHashes'].items():
                if hashfile(self.root/'source'/path)!=expected:raise ValueError('SOURCE_HASH_MISMATCH: '+path)
            self.databaseHash=hashfile(self.root/'index/semantic.db')
        except Exception:self.material.close();raise

    def expressions(self,files):return read_expressions(self.root,files)

    def prepare_expressions(self,files):
        from agent_context.expression_queries import ExpressionQueries
        return ExpressionQueries(self,self.expressions(files))

    def close(self):self.material.close()

    def __enter__(self):return self

    def __exit__(self,*exc):self.close()
