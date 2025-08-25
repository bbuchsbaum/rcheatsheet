#!/usr/bin/env python3
"""
rcheatsheet_v3.4.py
-------------------
Create a Micro-DSL v3.4 cheatsheet with semantic enhancements.
Extends v3.3 with constrained types, structured schemas, and semantic annotations.
Supports local directories and GitHub repositories.
"""

from __future__ import annotations
import argparse, os, pathlib, sys, datetime, hashlib, re
import litellm
from dotenv import load_dotenv
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import json
import tempfile
import shutil
import subprocess
from urllib.parse import urlparse

# Import v3.3 components
sys.path.insert(0, str(pathlib.Path(__file__).parent))

# Suppress import messages from v3.2
import os
import contextlib

@contextlib.contextmanager
def suppress_stderr():
    """Temporarily suppress stderr."""
    old_stderr = sys.stderr
    with open(os.devnull, 'w') as devnull:
        sys.stderr = devnull
        try:
            yield
        finally:
            sys.stderr = old_stderr

# Model aliases (copied from v3.3)
MODEL_ALIASES = {
    "gpt4": "gpt-4-turbo-preview",
    "gpt4-turbo": "gpt-4-turbo-preview",
    "gpt3.5": "gpt-3.5-turbo",
    "claude3-opus": "claude-3-opus-20240229",
    "claude3-sonnet": "claude-3-sonnet-20240229",
    "claude3-haiku": "claude-3-haiku-20240307",
    "gemini-pro": "gemini/gemini-pro",
    "gemini": "gemini/gemini-pro",
    "gemini2.5": "gemini/gemini-2.5-pro-latest",
    "gemini-2.5-pro": "gemini/gemini-2.5-pro-latest",
}

# Helper functions
def read_description(pkg_path: pathlib.Path) -> Tuple[str, str]:
    """Read package name and version from DESCRIPTION file."""
    desc_path = pkg_path / "DESCRIPTION"
    if not desc_path.exists():
        return "unknown", "0.0.0"
    
    desc_text = desc_path.read_text()
    pkg_name = "unknown"
    pkg_version = "0.0.0"
    
    for line in desc_text.split('\n'):
        if line.startswith('Package:'):
            pkg_name = line.split(':', 1)[1].strip()
        elif line.startswith('Version:'):
            pkg_version = line.split(':', 1)[1].strip()
    
    return pkg_name, pkg_version

def gather_package_code_v32(pkg_path: pathlib.Path, max_files: int = 50) -> str:
    """Gather package code from R files."""
    output = []
    
    # Add DESCRIPTION
    desc_path = pkg_path / "DESCRIPTION"
    if desc_path.exists():
        output.append("# === DESCRIPTION ===")
        output.append(desc_path.read_text())
    
    # Add NAMESPACE
    ns_path = pkg_path / "NAMESPACE"
    if ns_path.exists():
        output.append("\n# === NAMESPACE ===")
        output.append(ns_path.read_text())
    
    # Add R files
    r_dir = pkg_path / "R"
    if r_dir.exists():
        r_files = sorted(r_dir.glob("*.R"))[:max_files]
        for r_file in r_files:
            output.append(f"\n# === {r_file.name} ===")
            output.append(r_file.read_text())
    
    return "\n".join(output)

# Stub classes for compatibility
class CompilationConfigV33:
    def __init__(self, dialect="auto", compression="normal"):
        self.dialect = dialect
        self.compression = compression

class SymbolDictionaryV33:
    TAG_ABBREVIATIONS = {}
    SIDE_EFFECT_GLYPHS = {}

# ---------- 1. CONFIGURATION ------------------------------
APP_NAME = "rcheatsheet"
CONFIG_DIR = pathlib.Path.home() / ".config" / APP_NAME

# v3.4 specific files
PROMPT_V34_SOURCE = "microdsl_v3.4_source_prompt.md"
GRAMMAR_V34_SOURCE = "microdsl_v3.4_source.grammar"

# Fallback chain
PROMPT_V33_SOURCE = "microdsl_v3.3_source_prompt.md"
GRAMMAR_V33_SOURCE = "microdsl_v3.3_source.grammar"
PROMPT_V32 = "microdsl_v3.2_prompt.md"
GRAMMAR_V32 = "microdsl_v3.2.grammar"

# ---------- 2. SEMANTIC ENHANCEMENT COMPONENTS ------------

@dataclass
class ConstrainedType:
    """Represents a type with constraints."""
    base_type: str
    constraints: List[Any] = field(default_factory=list)
    
    def __str__(self):
        if not self.constraints:
            return self.base_type
        
        # Format constraints
        constraint_strs = []
        for c in self.constraints:
            if isinstance(c, EnumConstraint):
                constraint_strs.append(f'[{"|".join(c.values)}]')
            elif isinstance(c, RangeConstraint):
                constraint_strs.append(f'[{c.min}..{c.max}]')
            elif isinstance(c, PatternConstraint):
                constraint_strs.append(f'[/{c.pattern}/]')
            elif isinstance(c, ExcludeConstraint):
                constraint_strs.append(f'&!=[{",".join(map(str, c.values))}]')
                
        return self.base_type + ''.join(constraint_strs)

@dataclass
class EnumConstraint:
    """Enum constraint for allowed values."""
    values: List[str]

@dataclass
class RangeConstraint:
    """Range constraint for numeric types."""
    min: Any
    max: Any

@dataclass
class PatternConstraint:
    """Regex pattern constraint."""
    pattern: str

@dataclass
class ExcludeConstraint:
    """Exclusion constraint."""
    values: List[Any]

@dataclass
class StructuredSchema:
    """Schema for structured types like lists/environments."""
    fields: Dict[str, str]
    
    def __str__(self):
        field_strs = [f"{k}: {v}" for k, v in self.fields.items()]
        return "{" + ", ".join(field_strs) + "}"

@dataclass
class SemanticAnnotation:
    """Semantic annotation for parameters/slots."""
    annotation_type: str  # controls, affects, requires, etc.
    value: str
    
    def __str__(self):
        return f"@{self.annotation_type}:{self.value}"

class ConstraintParser:
    """Parses constrained type expressions."""
    
    @staticmethod
    def parse(type_expr: str) -> ConstrainedType:
        """Parse a type expression with constraints."""
        # Extract base type
        match = re.match(r'^(\w+(?:<\w+>)?)', type_expr)
        if not match:
            return ConstrainedType(type_expr)
            
        base_type = match.group(1)
        remainder = type_expr[len(base_type):]
        
        constraints = []
        
        # Parse enum constraint
        enum_match = re.match(r'^\[([^]]+)\]', remainder)
        if enum_match:
            values = [v.strip().strip('"') for v in enum_match.group(1).split('|')]
            constraints.append(EnumConstraint(values))
            remainder = remainder[len(enum_match.group(0)):]
        
        # Parse range constraint
        range_match = re.match(r'^\[([^.]+)\.\.([^]]+)\]', remainder)
        if range_match:
            min_val = range_match.group(1).strip()
            max_val = range_match.group(2).strip()
            constraints.append(RangeConstraint(min_val, max_val))
            remainder = remainder[len(range_match.group(0)):]
        
        # Parse pattern constraint
        pattern_match = re.match(r'^\[/([^/]+)/\]', remainder)
        if pattern_match:
            constraints.append(PatternConstraint(pattern_match.group(1)))
            remainder = remainder[len(pattern_match.group(0)):]
        
        # Parse exclusion constraint
        exclude_match = re.match(r'^&!=\[([^]]+)\]', remainder)
        if exclude_match:
            values = [v.strip() for v in exclude_match.group(1).split(',')]
            constraints.append(ExcludeConstraint(values))
            
        return ConstrainedType(base_type, constraints)
    
    @staticmethod
    def parse_schema(schema_str: str) -> StructuredSchema:
        """Parse a structured schema like lst{field:type, ...}."""
        match = re.match(r'^lst\{(.+)\}$', schema_str.strip())
        if not match:
            return None
            
        fields_str = match.group(1)
        fields = {}
        
        # Simple parser for field:type pairs
        for field_def in fields_str.split(','):
            field_def = field_def.strip()
            if ':' in field_def:
                name, type_expr = field_def.split(':', 1)
                fields[name.strip()] = type_expr.strip()
                
        return StructuredSchema(fields)

class SemanticParser:
    """Parses semantic annotations."""
    
    VALID_ANNOTATIONS = {
        'controls', 'affects', 'modifies', 'requires', 'conflicts',
        'extends', 'validates', 'range', 'length', 'pattern',
        'purpose', 'units', 'example', 'default-reason',
        'lifecycle', 'immutable', 'cached', 'lazy',
        'complexity', 'memory', 'parallel',
        'when', 'if', 'then', 'implies', 'min-rows', 'syntax'
    }
    
    @staticmethod
    def parse_annotations(text: str) -> List[SemanticAnnotation]:
        """Extract semantic annotations from text."""
        annotations = []
        
        # Find all @annotation:value patterns
        pattern = r'@(\w+[-\w]*):([^@\s]+(?:\s+[^@\s]+)*)'
        matches = re.finditer(pattern, text)
        
        for match in matches:
            ann_type = match.group(1)
            ann_value = match.group(2).strip()
            
            # Validate annotation type
            if ann_type in SemanticParser.VALID_ANNOTATIONS:
                annotations.append(SemanticAnnotation(ann_type, ann_value))
                
        return annotations

class SymbolDictionary(SymbolDictionaryV33):
    """Extended symbol dictionary for v3.4."""
    
    # Additional semantic symbols
    SEMANTIC_SYMBOLS = {
        "@controls:": "ctrl:",
        "@affects:": "aff:",
        "@requires:": "req:",
        "@validates:": "val:",
        "@purpose:": "purp:",
        "@units:": "unit:",
        "@lifecycle:": "lc:",
        "@when:": "when:",
        "@if:": "if:",
        "@then:": "then:",
    }
    
    CONSTRAINT_SYMBOLS = {
        "..": "‥",  # Range separator (shorter than ...)
        "[": "⟨",   # Constraint bracket start
        "]": "⟩",   # Constraint bracket end
        "|": "│",   # Already in v3.3
        "{": "⟪",   # Schema bracket start
        "}": "⟫",   # Schema bracket end
    }

class DSLCompiler:
    """Compiles v3.4 source format to compressed format."""
    
    def __init__(self, config: CompilationConfigV33):
        self.config = config
        self.symbols = SymbolDictionary()
        self.type_aliases: Dict[str, str] = {}
        self.verbatim_blocks: Dict[str, str] = {}
        self.source_lines: List[str] = []
        self.constraint_refs: Dict[str, str] = {}  # For @constraint definitions
        
    def compile(self, source: str) -> str:
        """Compile source DSL to compressed format."""
        self.source_lines = source.strip().split('\n')
        output = []
        
        # Determine dialect
        if self.config.dialect == "auto" and self.config.probe_model:
            probe_result = TokenizerProbe.probe(self.config.probe_model)
            self.config.dialect = probe_result["recommended_dialect"]
        elif self.config.dialect == "auto":
            self.config.dialect = "ascii"  # Safe default
            
        # Generate header
        output.extend(self._generate_header(source))
        
        # Process content
        output.append("\n#B  // Body")
        
        i = 0
        while i < len(self.source_lines):
            line = self.source_lines[i]
            
            # Skip empty lines and comments
            if not line.strip() or line.strip().startswith('#'):
                i += 1
                continue
                
            # Type aliases section
            if line.startswith('## Type Aliases:'):
                i = self._process_type_aliases(i + 1)
                if self.type_aliases:
                    output.extend(self._emit_type_dictionary())
                continue
                
            # Constraint definitions (v3.4)
            if line.strip().startswith('@constraint'):
                i = self._process_constraint_definition(i)
                continue
                
            # Process entries
            if line.strip().startswith('@'):
                compiled, next_i = self._compile_entry(i)
                if compiled:
                    output.append(compiled)
                i = next_i
            else:
                i += 1
                
        # Add constraint definitions
        if self.constraint_refs:
            output.extend(self._emit_constraint_dictionary())
            
        # Add verbatim blocks
        if self.verbatim_blocks:
            output.extend(self._emit_verbatim_blocks())
            
        return '\n'.join(output)
    
    def _compile_entry(self, start_idx: int) -> Tuple[Optional[str], int]:
        """Compile a single entry."""
        line = self.source_lines[start_idx].strip()
        
        # Gather all lines for this entry
        entry_lines = [line]
        i = start_idx + 1
        while i < len(self.source_lines):
            next_line = self.source_lines[i]
            if not next_line.strip():
                break
            if next_line[0] not in ' \t':  # Not indented
                break
            entry_lines.append(next_line)
            i += 1
            
        # Check for verbatim block
        verbatim_start = None
        for j, el in enumerate(entry_lines):
            if '```verbatim' in el:
                verbatim_start = j
                break
                
        if verbatim_start is not None:
            # Extract verbatim content
            verbatim_lines = []
            for j in range(verbatim_start + 1, len(entry_lines)):
                if '```' in entry_lines[j]:
                    break
                verbatim_lines.append(entry_lines[j])
                
            # Store verbatim block
            verbatim_id = f"V{len(self.verbatim_blocks)}"
            self.verbatim_blocks[verbatim_id] = '\n'.join(verbatim_lines)
            
            # Replace with reference
            entry_lines = entry_lines[:verbatim_start] + [f"  {{{{verbatim:{verbatim_id}}}}}"]
            
        # Compile the entry
        compiled = self._compile_entry_lines(entry_lines)
        return (compiled, i)
    
    def _generate_header(self, source: str) -> List[str]:
        """Generate compilation header for v3.4."""
        source_hash = hashlib.sha256(source.encode()).hexdigest()[:12]
        dialect = self.config.dialect
        
        header = [
            "#MicroDSL-v3.4-cmp",
            f"#features:constraints,schemas,semantics",
            f"#dialect:{dialect}",
            f"#source:{source_hash}",
            f"#compression:{self.config.compression}",
            "#generated:" + datetime.datetime.now().isoformat(),
            ""
        ]
        
        # Extended symbol dictionary
        if dialect == "unicode":
            header.extend([
                "#H  // Symbol dictionary",
                "K:package F:function D:data C:class G:generic M:method",
                "A:arg R:return T:type S:slot V:validity",
                "+:export -:internal →:returns ∷:namespace ⋯:ellipsis",
                "⟨:enum-start ⟩:enum-end ‥:range │:or ⟪:schema-start ⟫:schema-end",
                "@:annotation ctrl:controls aff:affects req:requires",
                "val:validates purp:purpose unit:units lc:lifecycle",
                "📖:read 💾:write 📊:plot 🖨️:print 🌐:network ⚙️:options",
            ])
        else:
            header.extend([
                "#H  // Symbol dictionary (ASCII)",
                "K:package F:function D:data C:class G:generic M:method",
                "A:arg R:return T:type S:slot V:validity",
                "+:export -:internal ->:returns :::namespace ...:ellipsis",
                "[:enum-start ]:enum-end ..:range |:or {:schema-start }:schema-end",
                "@:annotation ctrl:controls aff:affects req:requires",
                "val:validates purp:purpose unit:units lc:lifecycle",
                "FS_R:read FS_W:write PLOT:plot PRINT:print NET:network OPT:options",
            ])
            
        return header
    
    def _process_constraint_definition(self, start_idx: int) -> int:
        """Process @constraint definition."""
        line = self.source_lines[start_idx]
        match = re.match(r'@constraint\s+(\w+)\s*\|\s*(.+)', line.strip())
        if not match:
            return start_idx + 1
            
        name, desc = match.groups()
        
        # Gather constraint details from following lines
        i = start_idx + 1
        constraint_def = {'desc': desc, 'properties': {}}
        
        while i < len(self.source_lines):
            next_line = self.source_lines[i].strip()
            if not next_line or not next_line.startswith(' '):
                break
                
            # Parse constraint properties
            prop_match = re.match(r'(\w+):\s*(.+)', next_line.strip())
            if prop_match:
                prop_name, prop_value = prop_match.groups()
                constraint_def['properties'][prop_name] = prop_value
            i += 1
            
        # Store constraint reference
        ref_id = hashlib.md5(name.encode()).hexdigest()[:6]
        self.constraint_refs[name] = {
            'id': ref_id,
            'definition': constraint_def
        }
        
        return i
    
    def _compile_parameters_v34(self, params: str) -> str:
        """Compile parameters with v3.4 constraint support."""
        # Handle ellipsis
        ellipsis = "⋯" if self.config.dialect == "unicode" else "..."
        params = params.replace('...', ellipsis)
        
        compressed = []
        for param in params.split(','):
            param = param.strip()
            if not param:
                continue
                
            # Parse parameter with constraints
            param_match = re.match(r'(\w+):(.+?)(\?)?(?:=(.+))?$', param)
            if param_match:
                name, type_expr, optional, default = param_match.groups()
                
                # Parse constrained type
                constrained_type = ConstraintParser.parse(type_expr)
                
                # Check for structured schema
                if type_expr.startswith('lst{'):
                    schema = ConstraintParser.parse_schema(type_expr)
                    if schema:
                        # Compress schema
                        compressed_schema = self._compress_schema(schema)
                        type_str = f"lst{compressed_schema}"
                    else:
                        type_str = self._compress_type(str(constrained_type))
                else:
                    type_str = self._compress_constrained_type(constrained_type)
                
                # Build parameter string
                if self.config.compression == "max":
                    # Ultra compression: types only
                    compressed.append(type_str)
                else:
                    # Normal compression
                    param_str = f"{name}({type_str}"
                    if optional:
                        param_str += "?"
                    if default:
                        param_str += f"={self._compress_value(default)}"
                    param_str += ")"
                    compressed.append(param_str)
            else:
                compressed.append(param)
                
        return ','.join(compressed)
    
    def _compress_constrained_type(self, ctype: ConstrainedType) -> str:
        """Compress a constrained type."""
        base = self._compress_type(ctype.base_type)
        
        if not ctype.constraints:
            return base
            
        # Compress constraints
        constraint_parts = []
        for c in ctype.constraints:
            if isinstance(c, EnumConstraint):
                if self.config.dialect == "unicode":
                    values = '│'.join(c.values)
                    constraint_parts.append(f"⟨{values}⟩")
                else:
                    values = '|'.join(c.values)
                    constraint_parts.append(f"[{values}]")
                    
            elif isinstance(c, RangeConstraint):
                if self.config.dialect == "unicode":
                    constraint_parts.append(f"⟨{c.min}‥{c.max}⟩")
                else:
                    constraint_parts.append(f"[{c.min}..{c.max}]")
                    
            elif isinstance(c, PatternConstraint):
                # Patterns stay as-is for clarity
                constraint_parts.append(f"[/{c.pattern}/]")
                
        return base + ''.join(constraint_parts)
    
    def _compress_schema(self, schema: StructuredSchema) -> str:
        """Compress a structured schema."""
        if self.config.compression == "max":
            # Ultra compression: field names abbreviated
            compressed_fields = []
            for field, type_expr in schema.fields.items():
                # Take first 3 chars of field name
                abbrev = field[:3]
                compressed_fields.append(f"{abbrev}:{self._compress_type(type_expr)}")
            return ','.join(compressed_fields)
        else:
            # Normal compression
            compressed_fields = []
            for field, type_expr in schema.fields.items():
                compressed_fields.append(f"{field}:{self._compress_type(type_expr)}")
            return ','.join(compressed_fields)
    
    def _compile_semantic_annotations(self, lines: List[str]) -> str:
        """Compile semantic annotations from description lines."""
        annotations = []
        
        for line in lines:
            if line.strip().startswith('- '):
                # Extract annotations from description
                anns = SemanticParser.parse_annotations(line)
                for ann in anns:
                    # Compress annotation
                    compressed = self._compress_annotation(ann)
                    annotations.append(compressed)
                    
        return ' '.join(annotations) if annotations else ''
    
    def _compress_annotation(self, ann: SemanticAnnotation) -> str:
        """Compress a semantic annotation."""
        # Use abbreviated forms
        type_map = {
            'controls': 'ctrl',
            'affects': 'aff',
            'requires': 'req',
            'validates': 'val',
            'purpose': 'purp',
            'units': 'unit',
            'lifecycle': 'lc',
        }
        
        compressed_type = type_map.get(ann.annotation_type, ann.annotation_type[:4])
        
        if self.config.compression == "max":
            # Ultra compression: value abbreviation
            value = ann.value[:10] if len(ann.value) > 10 else ann.value
            return f"@{compressed_type}:{value}"
        else:
            return f"@{compressed_type}:{ann.value}"
    
    def _compile_entry_lines(self, lines: List[str]) -> Optional[str]:
        """Compile entry lines with v3.4 features."""
        if not lines:
            return None
            
        main_line = lines[0].strip()
        metadata_lines = [l.strip() for l in lines[1:] if l.strip()]
        
        # Parse sigil
        match = re.match(r'(@\w+)\s+(.+)', main_line)
        if not match:
            return None
            
        sigil, rest = match.groups()
        
        # Get compressed sigil
        compressed_sigil = self.symbols.CORE_SYMBOLS.get(sigil, sigil[1].upper())
        
        # Parse based on sigil type
        if sigil == '@pkg':
            return self._compile_package(compressed_sigil, rest)
        elif sigil in ['@f', '@s3g', '@s4g', '@s7g', '@s3m', '@s4m', '@s7m']:
            return self._compile_function_v34(compressed_sigil, rest, metadata_lines)
        elif sigil in ['@s3c', '@s4c', '@s7c', '@r6c']:
            return self._compile_class_v34(compressed_sigil, rest, metadata_lines)
        elif sigil == '@d':
            return self._compile_data(compressed_sigil, rest, metadata_lines)
        elif sigil == '@x':
            return self._compile_reexport(compressed_sigil, rest, metadata_lines)
            
        return None
    
    def _compile_function_v34(self, sigil: str, rest: str, metadata: List[str]) -> str:
        """Compile function with v3.4 semantic annotations."""
        # Parse function signature with possible return schema
        sig_match = re.match(
            r'(\w+)\s*\((.*?)\)\s*\|\s*(.+?)(?:\s*->\s*(.+?))?$', 
            rest
        )
        if not sig_match:
            return f"+{sigil} {rest}"
            
        name, params, desc, ret_type = sig_match.groups()
        
        # Build compressed output
        parts = [f"+{sigil}", name]
        
        # Compile parameters with v3.4 support
        if params.strip():
            comp_params = self._compile_parameters_v34(params)
            parts.append(f"A:{comp_params}")
            
        # Handle return type (might be structured)
        if ret_type:
            arrow = "→" if self.config.dialect == "unicode" else "->"
            
            # Check for structured return
            if ret_type.strip().startswith('lst{'):
                schema = ConstraintParser.parse_schema(ret_type.strip())
                if schema:
                    compressed_schema = self._compress_schema(schema)
                    parts.append(f"{arrow}lst{{{compressed_schema}}}")
                else:
                    parts.append(f"{arrow}{self._compress_type(ret_type)}")
            else:
                parts.append(f"{arrow}{self._compress_type(ret_type)}")
                
        # Process metadata including semantic annotations
        tags = self._compile_metadata(metadata)
        if tags:
            parts.append(tags)
            
        # Extract and compile semantic annotations
        semantic_anns = self._compile_semantic_annotations(metadata)
        if semantic_anns:
            parts.append(semantic_anns)
            
        return ' '.join(parts)
    
    def _compile_class_v34(self, sigil: str, rest: str, metadata: List[str]) -> str:
        """Compile class with v3.4 semantic annotations on slots."""
        match = re.match(r'(\w+)\s*\|\s*(.+)', rest)
        if not match:
            return f"{sigil} {rest}"
            
        name, desc = match.groups()
        
        # Extract slots/fields with annotations
        slots = []
        slot_annotations = {}
        validity = None
        
        for line in metadata:
            if 'slots:' in line or 'fields:' in line:
                # Parse slots with potential annotations
                slot_match = re.search(r'(?:slots|fields):\s*(.+?)(?:\s*@|$)', line)
                if slot_match:
                    slot_str = slot_match.group(1)
                    
                    # Parse individual slots
                    for slot_def in slot_str.split(','):
                        slot_def = slot_def.strip()
                        # Handle slots with types and constraints
                        slot_parts = re.match(r'(\w+)\s*\((.+?)\)', slot_def)
                        if slot_parts:
                            slot_name = slot_parts.group(1)
                            slot_type = slot_parts.group(2)
                            
                            # Parse constrained type
                            ctype = ConstraintParser.parse(slot_type)
                            compressed = self._compress_constrained_type(ctype)
                            slots.append(f"{slot_name}({compressed})")
                        else:
                            slots.append(slot_def)
                            
                # Extract annotations for this line
                anns = SemanticParser.parse_annotations(line)
                if anns:
                    slot_annotations[line] = anns
                    
            elif 'validity:' in line:
                val_match = re.search(r'validity:\s*(.+)', line)
                if val_match:
                    validity = val_match.group(1)
                    
        # Build output
        output = f"{sigil} {name}"
        if slots:
            slot_str = ','.join(slots)
            output += f" S:{slot_str}"
        if validity:
            output += f" V:{validity}"
            
        # Add slot annotations
        for anns in slot_annotations.values():
            for ann in anns:
                compressed = self._compress_annotation(ann)
                output += f" {compressed}"
                
        return output
    
    def _compress_type(self, type_str: str) -> str:
        """Compress a type expression with v3.4 support."""
        # Handle reference to constraint definitions
        if type_str.startswith('@ref:'):
            ref_name = type_str[5:]
            if ref_name in self.constraint_refs:
                return f"@{self.constraint_refs[ref_name]['id']}"
                
        # Apply type aliases
        for alias, expansion in self.type_aliases.items():
            type_str = type_str.replace(expansion, alias)
            
        # Common compressions
        type_str = type_str.replace('?=NULL', '?')
        type_str = type_str.replace('NULL', '∅' if self.config.dialect == "unicode" else 'NULL')
        
        return type_str
    
    def _compress_value(self, value: str) -> str:
        """Compress a default value."""
        # Remove quotes from simple strings
        if value.startswith('"') and value.endswith('"'):
            inner = value[1:-1]
            if inner.isalnum():
                return inner
                
        return value
    
    def _emit_constraint_dictionary(self) -> List[str]:
        """Emit constraint definitions section."""
        output = ["\n#C  // Constraint definitions"]
        
        for name, info in self.constraint_refs.items():
            ref_id = info['id']
            defn = info['definition']
            
            # Compress constraint definition
            props = []
            for prop, value in defn['properties'].items():
                props.append(f"{prop[:3]}:{value}")
                
            output.append(f"@{ref_id} = {' '.join(props)}")
            
        return output
    
    def _emit_type_dictionary(self) -> List[str]:
        """Generate type dictionary section."""
        output = ["\n#T  // Type aliases"]
        for alias, expansion in sorted(self.type_aliases.items()):
            # Apply compression to the expansion
            compressed = self._compress_type(expansion)
            output.append(f"{alias}={compressed}")
        return output
    
    def _emit_verbatim_blocks(self) -> List[str]:
        """Emit verbatim block section."""
        if not self.verbatim_blocks:
            return []
            
        output = ["\n#V  // Verbatim blocks"]
        for block_id, content in self.verbatim_blocks.items():
            output.append(f"\n#{block_id}")
            output.append(content)
            
        return output
    
    # Inherit other methods from parent
    def _compile_package(self, sigil: str, rest: str) -> str:
        """Compile package directive."""
        match = re.match(r'(\w+)\s*\|\s*(.+)', rest)
        if match:
            name, desc = match.groups()
            # Truncate description in max compression
            if self.config.compression == "max":
                desc = desc[:40] + "..." if len(desc) > 40 else desc
            return f"{sigil} {name} │ {desc}"
        return f"{sigil} {rest}"
    
    def _compile_data(self, sigil: str, rest: str, metadata: List[str]) -> str:
        """Compile data object."""
        return f"{sigil} {rest}"
    
    def _compile_reexport(self, sigil: str, rest: str, metadata: List[str]) -> str:
        """Compile re-export."""
        sep = "∷" if self.config.dialect == "unicode" else "::"
        rest = rest.replace('::', sep)
        
        # Compile any metadata
        tags = self._compile_metadata(metadata)
        
        output = f"{sigil} {rest}"
        if tags:
            output += f" {tags}"
            
        return output
    
    def _compile_metadata(self, lines: List[str]) -> str:
        """Compile metadata tags."""
        tags = []
        
        for line in lines:
            # Skip description bullets with semantic annotations
            if line.startswith('- ') and '@' in line:
                continue
                
            # Process tags
            if line.startswith('+'):
                # Apply tag abbreviations
                tag = line
                for long_form, short_form in self.symbols.TAG_ABBREVIATIONS.items():
                    if tag.startswith(long_form):
                        tag = tag.replace(long_form, short_form, 1)
                        break
                        
                # Handle side effects specially
                if tag.startswith('+side:') or tag.startswith('!'):
                    tag = self._compile_side_effects(tag)
                    
                tags.append(tag[1:])  # Remove leading +
                
            # Handle special markers
            elif line.startswith('!cov'):
                tags.append(line)
            elif line.startswith('verbatim:'):
                tags.append(line)
                
        return ' '.join(tags)
    
    def _compile_side_effects(self, tag: str) -> str:
        """Compile side effect tags to glyphs if possible."""
        if self.config.dialect != "unicode":
            return tag
            
        # Try to match patterns and replace with glyphs
        for pattern, glyph in self.symbols.SIDE_EFFECT_GLYPHS.items():
            if pattern in tag:
                return tag.replace(f"+side:{pattern}", f"+{glyph}")
                
        return tag

# ---------- 3. HEURISTIC DETECTION FUNCTIONS ---------------

def detect_enums(code: str) -> Dict[str, List[str]]:
    """Detect enum constraints from match.arg() and switch() patterns."""
    enums = {}
    
    # Pattern 1: match.arg(param, c("opt1", "opt2", ...))
    match_arg_pattern = r'match\.arg\s*\(\s*(\w+)\s*,\s*c\s*\((.*?)\)'
    for match in re.finditer(match_arg_pattern, code, re.DOTALL):
        param = match.group(1)
        values_str = match.group(2)
        # Extract quoted values
        values = re.findall(r'"([^"]+)"', values_str)
        if values:
            enums[param] = values
    
    # Pattern 2: switch(param, "opt1" = ..., "opt2" = ...)
    switch_pattern = r'switch\s*\(\s*(\w+)\s*,([^)]+)\)'
    for match in re.finditer(switch_pattern, code, re.DOTALL):
        param = match.group(1)
        cases_str = match.group(2)
        # Extract case labels
        values = re.findall(r'"([^"]+)"\s*=', cases_str)
        if values:
            enums[param] = values
    
    return enums

def detect_ranges(code: str) -> Dict[str, Tuple[str, str]]:
    """Detect range constraints from assertions and comparisons."""
    ranges = {}
    
    # Pattern 1: stopifnot(param >= min && param <= max)
    stopifnot_pattern = r'stopifnot\s*\(.*?(\w+)\s*>=\s*([\d.]+).*?\1\s*<=\s*([\d.]+)'
    for match in re.finditer(stopifnot_pattern, code):
        param = match.group(1)
        min_val = match.group(2)
        max_val = match.group(3)
        ranges[param] = (min_val, max_val)
    
    # Pattern 2: if (param < min || param > max) stop(...)
    if_pattern = r'if\s*\(.*?(\w+)\s*<\s*([\d.]+)\s*\|\|.*?\1\s*>\s*([\d.]+)'
    for match in re.finditer(if_pattern, code):
        param = match.group(1)
        min_val = match.group(2)
        max_val = match.group(3)
        ranges[param] = (min_val, max_val)
    
    # Pattern 3: checkmate assertions
    checkmate_pattern = r'check(?:Numeric|Integer|Double)\s*\(\s*(\w+).*?lower\s*=\s*([\d.-]+).*?upper\s*=\s*([\d.-]+)'
    for match in re.finditer(checkmate_pattern, code):
        param = match.group(1)
        min_val = match.group(2)
        max_val = match.group(3)
        ranges[param] = (min_val, max_val)
    
    return ranges

def detect_side_effects(code: str) -> List[str]:
    """Detect side effects from function calls."""
    effects = []
    
    # File system operations
    fs_patterns = [
        r'\b(read\.\w+|write\.\w+|file\.\w+|dir\.\w+|save|load|source)\s*\(',
        r'\b(readRDS|saveRDS|readLines|writeLines)\s*\('
    ]
    for pattern in fs_patterns:
        if re.search(pattern, code):
            effects.append('fs')
            break
    
    # Plotting operations
    plot_patterns = [
        r'\b(plot|ggplot|grid\.\w+|par|dev\.\w+)\s*\(',
        r'\b(graphics::\w+|lattice::\w+|ggplot2::\w+)\s*\('
    ]
    for pattern in plot_patterns:
        if re.search(pattern, code):
            effects.append('plot')
            break
    
    # Console output
    console_patterns = [
        r'\b(message|warning|cat|print|str)\s*\(',
        r'\b(packageStartupMessage|stop)\s*\('
    ]
    for pattern in console_patterns:
        if re.search(pattern, code):
            effects.append('console')
            break
    
    # Network operations
    network_patterns = [
        r'\b(download\.file|httr::\w+|curl::\w+|RCurl::\w+)\s*\(',
        r'\b(GET|POST|PUT|DELETE)\s*\('
    ]
    for pattern in network_patterns:
        if re.search(pattern, code):
            effects.append('network')
            break
    
    # Options/environment
    options_patterns = [
        r'\b(options|Sys\.setenv|Sys\.setlocale)\s*\(',
        r'\b(par|setwd)\s*\('
    ]
    for pattern in options_patterns:
        if re.search(pattern, code):
            effects.append('options')
            break
    
    # Database operations
    db_patterns = [
        r'\b(DBI::db\w+|dbConnect|dbDisconnect|dbSendQuery)\s*\(',
        r'\b(sqlQuery|odbcConnect)\s*\('
    ]
    for pattern in db_patterns:
        if re.search(pattern, code):
            effects.append('db')
            break
    
    return effects

def detect_determinism(code: str) -> bool:
    """Check if code contains non-deterministic operations."""
    # RNG functions
    rng_patterns = [
        r'\b(runif|rnorm|rbinom|rpois|sample|r[a-z]+)\s*\(',
        r'\b(set\.seed|RNGkind)\s*\('
    ]
    
    for pattern in rng_patterns:
        if re.search(pattern, code):
            return False
    
    # Parallel operations (may be non-deterministic)
    parallel_patterns = [
        r'\b(mclapply|parLapply|foreach|future)\s*\(',
        r'\b(parallel::|future::|foreach::)\w+\s*\('
    ]
    
    for pattern in parallel_patterns:
        if re.search(pattern, code):
            return False
    
    return True

def detect_pipe_compatibility(func_code: str) -> str:
    """Detect pipe compatibility from function signature and return type."""
    # Extract first parameter and return type
    func_pattern = r'function\s*\(([^)]+)\)'
    match = re.search(func_pattern, func_code)
    
    if not match:
        return ""
    
    params = match.group(1)
    first_param = params.split(',')[0].strip()
    
    # Check if first param is data-like
    data_patterns = ['data', 'df', 'tbl', '.data', 'x']
    is_data_input = any(pat in first_param.lower() for pat in data_patterns)
    
    if not is_data_input:
        return ""
    
    # Check return type (simplified heuristic)
    # If function returns invisible() or doesn't return, it's pipe:in
    # If it returns the modified data, it's pipe:in|out
    if 'invisible(' in func_code:
        return "in"
    elif any(f'return({p})' in func_code for p in ['data', 'df', 'tbl', '.data', 'x']):
        return "in|out"
    else:
        return "in"

def parse_namespace_exports(namespace_path: pathlib.Path) -> Dict[str, List[str]]:
    """Parse NAMESPACE file for authoritative exports."""
    exports = {
        'functions': [],
        'S3methods': [],
        'S4methods': [],
        'S4classes': [],
        'patterns': []
    }
    
    if not namespace_path.exists():
        return exports
    
    content = namespace_path.read_text()
    
    # Parse export() statements
    for match in re.finditer(r'export\(([^)]+)\)', content):
        symbols = match.group(1).split(',')
        exports['functions'].extend([s.strip().strip('"') for s in symbols])
    
    # Parse S3method() statements
    for match in re.finditer(r'S3method\(([^,]+),\s*([^)]+)\)', content):
        generic = match.group(1).strip().strip('"')
        class_name = match.group(2).strip().strip('"')
        exports['S3methods'].append(f"{generic}.{class_name}")
    
    # Parse exportClasses()
    for match in re.finditer(r'exportClasses\(([^)]+)\)', content):
        classes = match.group(1).split(',')
        exports['S4classes'].extend([c.strip().strip('"') for c in classes])
    
    # Parse exportMethods()
    for match in re.finditer(r'exportMethods\(([^)]+)\)', content):
        methods = match.group(1).split(',')
        exports['S4methods'].extend([m.strip().strip('"') for m in methods])
    
    # Parse exportPattern()
    for match in re.finditer(r'exportPattern\(([^)]+)\)', content):
        pattern = match.group(1).strip().strip('"')
        exports['patterns'].append(pattern)
    
    return exports

def gather_enhanced_package_info(pkg_path: pathlib.Path, max_files: int = 50) -> Dict[str, Any]:
    """Gather enhanced package information including heuristics."""
    info = {
        'namespace_exports': {},
        'enums': {},
        'ranges': {},
        'side_effects': [],
        'code': '',
        'description': {}
    }
    
    # Parse NAMESPACE
    namespace_path = pkg_path / "NAMESPACE"
    info['namespace_exports'] = parse_namespace_exports(namespace_path)
    
    # Get package code
    code_result = gather_package_code_v32(pkg_path, max_files)
    info['code'] = code_result
    
    # Apply heuristics to detect patterns
    info['enums'] = detect_enums(code_result)
    info['ranges'] = detect_ranges(code_result)
    info['side_effects'] = detect_side_effects(code_result)
    
    # Parse DESCRIPTION
    desc_path = pkg_path / "DESCRIPTION"
    if desc_path.exists():
        info['description'] = read_description(pkg_path)
    
    return info

# ---------- 4. GITHUB SUPPORT -----------------------------

def is_github_url(path_or_url: str) -> bool:
    """Check if the input is a GitHub URL."""
    patterns = [
        r'^https?://github\.com/[\w-]+/[\w.-]+',
        r'^git@github\.com:[\w-]+/[\w.-]+',
        r'^github\.com/[\w-]+/[\w.-]+',
        r'^[\w-]+/[\w.-]+$'  # Simple owner/repo format
    ]
    return any(re.match(pattern, path_or_url) for pattern in patterns)

def parse_github_url(url: str) -> Tuple[str, str, Optional[str]]:
    """Parse GitHub URL to extract owner, repo, and branch/tag."""
    # Handle different GitHub URL formats
    url = url.strip().rstrip('/')
    
    # Simple owner/repo format
    if '/' in url and not url.startswith('http') and not url.startswith('git@'):
        parts = url.split('/')
        if len(parts) == 2:
            return parts[0], parts[1], None
        elif len(parts) == 3:  # owner/repo/branch
            return parts[0], parts[1], parts[2]
    
    # Remove protocol and domain
    if url.startswith('http'):
        parsed = urlparse(url)
        path = parsed.path.strip('/')
    elif url.startswith('git@github.com:'):
        path = url.replace('git@github.com:', '')
    elif url.startswith('github.com/'):
        path = url.replace('github.com/', '')
    else:
        path = url
    
    # Remove .git extension if present
    if path.endswith('.git'):
        path = path[:-4]
    
    # Parse path
    parts = path.split('/')
    if len(parts) >= 2:
        owner = parts[0]
        repo = parts[1]
        
        # Check for branch/tag in URL
        branch = None
        if len(parts) > 2:
            # Could be /tree/branch or /blob/branch or just /branch
            if parts[2] in ['tree', 'blob'] and len(parts) > 3:
                branch = '/'.join(parts[3:])
            elif parts[2] not in ['issues', 'pulls', 'wiki', 'releases']:
                branch = '/'.join(parts[2:])
        
        return owner, repo, branch
    
    raise ValueError(f"Could not parse GitHub URL: {url}")

def clone_github_repo(owner: str, repo: str, branch: Optional[str] = None) -> pathlib.Path:
    """Clone a GitHub repository to a temporary directory."""
    # Create temp directory
    temp_dir = tempfile.mkdtemp(prefix=f"rcheatsheet_{repo}_")
    repo_path = pathlib.Path(temp_dir) / repo
    
    # Build clone command
    clone_url = f"https://github.com/{owner}/{repo}.git"
    clone_cmd = ["git", "clone", "--depth", "1"]
    
    if branch:
        clone_cmd.extend(["--branch", branch])
    
    clone_cmd.extend([clone_url, str(repo_path)])
    
    print(f"📥 Cloning {owner}/{repo}" + (f" (branch: {branch})" if branch else "..."), file=sys.stderr)
    
    try:
        result = subprocess.run(
            clone_cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode != 0:
            shutil.rmtree(temp_dir, ignore_errors=True)
            error_msg = result.stderr or result.stdout
            raise RuntimeError(f"Failed to clone repository: {error_msg}")
        
        print(f"✅ Cloned to temporary directory", file=sys.stderr)
        return repo_path
        
    except subprocess.TimeoutExpired:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError("Repository clone timed out after 60 seconds")
    except Exception as e:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise RuntimeError(f"Failed to clone repository: {e}")

def find_r_package_in_repo(repo_path: pathlib.Path) -> pathlib.Path:
    """Find R package in repository (might be in root or subdirectory)."""
    # Check if root is an R package
    if (repo_path / "DESCRIPTION").exists():
        return repo_path
    
    # Check common subdirectories
    for subdir in ["pkg", "package", "R", repo_path.name]:
        pkg_path = repo_path / subdir
        if (pkg_path / "DESCRIPTION").exists():
            print(f"📦 Found R package in {subdir}/ subdirectory", file=sys.stderr)
            return pkg_path
    
    # Search for DESCRIPTION files
    desc_files = list(repo_path.glob("**/DESCRIPTION"))
    if desc_files:
        # Filter out irrelevant paths
        valid_desc = [
            f for f in desc_files 
            if not any(part.startswith('.') for part in f.relative_to(repo_path).parts)
            and 'node_modules' not in str(f)
            and 'vendor' not in str(f)
        ]
        
        if valid_desc:
            pkg_path = valid_desc[0].parent
            rel_path = pkg_path.relative_to(repo_path)
            print(f"📦 Found R package in {rel_path}/", file=sys.stderr)
            return pkg_path
    
    raise FileNotFoundError(
        f"No R package found in repository. "
        f"Searched for DESCRIPTION file in {repo_path}"
    )

# ---------- 5. MAIN SCRIPT COMPONENTS ---------------------

def load_v34_config() -> Tuple[str, str, str]:
    """Load v3.4 configuration files."""
    # Check current directory first, then config directory
    current_dir = pathlib.Path.cwd()
    
    # Try different versions and locations
    search_locations = [
        # v3.4 files
        (current_dir / PROMPT_V34_SOURCE, current_dir / GRAMMAR_V34_SOURCE, "v3.4"),
        (CONFIG_DIR / PROMPT_V34_SOURCE, CONFIG_DIR / GRAMMAR_V34_SOURCE, "v3.4"),
        # v3.3 files
        (current_dir / PROMPT_V33_SOURCE, current_dir / GRAMMAR_V33_SOURCE, "v3.3"),
        (CONFIG_DIR / PROMPT_V33_SOURCE, CONFIG_DIR / GRAMMAR_V33_SOURCE, "v3.3"),
        # v3.2 files
        (current_dir / PROMPT_V32, current_dir / GRAMMAR_V32, "v3.2"),
        (CONFIG_DIR / PROMPT_V32, CONFIG_DIR / GRAMMAR_V32, "v3.2"),
        # v3.0/v3.1 files (original naming)
        (CONFIG_DIR / "microdsl_prompt.md", CONFIG_DIR / "microdsl.grammar", "v3.0/v3.1"),
    ]
    
    for prompt_path, grammar_path, version in search_locations:
        if prompt_path.exists():
            # Found a valid prompt file
            if "current" in str(prompt_path.parent) or prompt_path.parent == current_dir:
                print(f"Info: Using {version} files from current directory", file=sys.stderr)
            else:
                print(f"Info: Using {version} files from config directory", file=sys.stderr)
            
            prompt = prompt_path.read_text(encoding="utf-8").strip()
            grammar = grammar_path.read_text(encoding="utf-8").strip() if grammar_path.exists() else ""
            
            return prompt, grammar, version
    
    # No files found
    raise FileNotFoundError(
        f"No prompt files found. Searched for:\n" +
        "\n".join(f"  - {p[0]}" for p in search_locations)
    )

def get_verbosity_instructions(level: int) -> str:
    """Generate verbosity-specific instructions based on level 1-10."""
    
    if level <= 2:
        # Minimal
        return """
**VERBOSITY LEVEL {level} - MINIMAL**
- Include ONLY function signatures and return types
- NO semantic annotations (@controls, @purpose, etc.)
- NO parameter descriptions beyond type
- Include only essential metadata: +family, +pipe
- Skip constraint definitions unless absolutely critical
- Target ≤ 150 lines
- Use shortest possible descriptions (3-5 words max)
""".format(level=level)
    
    elif level <= 4:
        # Concise (default range)
        return """
**VERBOSITY LEVEL {level} - CONCISE**
- Include function signatures with brief descriptions
- Add only critical semantic annotations (@requires for important preconditions)
- Include key metadata tags: +family, +pipe, +side, +nse
- Include constraint definitions for enums and ranges
- Target ≤ 250 lines
- Keep descriptions concise (5-10 words)
""".format(level=level)
    
    elif level <= 6:
        # Standard
        return """
**VERBOSITY LEVEL {level} - STANDARD**
- Include function signatures with clear descriptions
- Add semantic annotations: @purpose, @controls, @requires
- Include performance hints: +perf:O(...), +mem, +compute
- Add @example values for complex parameters
- Include @default-reason where helpful
- Target ≤ 350 lines
- Use descriptive text (10-15 words where needed)
""".format(level=level)
    
    elif level <= 8:
        # Detailed
        return """
**VERBOSITY LEVEL {level} - DETAILED**
- Include comprehensive function descriptions
- Full semantic annotations for all non-trivial parameters
- Add @when conditions and @implies consequences
- Include 3-4 line code examples for complex functions
- Detailed side-effect descriptions with sub-facets
- Add @validates constraints for all validations
- Include +calls and +wraps for implementation details
- Target ≤ 450 lines
- Provide explanatory descriptions (15-20 words)
""".format(level=level)
    
    else:
        # Comprehensive (9-10)
        return """
**VERBOSITY LEVEL {level} - COMPREHENSIVE**
- Maximum detail for all functions and parameters
- Complete semantic annotations including @cached, @lazy, @immutable
- Include algorithm descriptions in comments for complex functions
- Full code examples (up to 6 lines) for non-trivial usage
- Detailed @requires conditions with rationale
- Complete lifecycle annotations (@lifecycle:stage)
- Include implementation notes where insightful
- Add @units, @affects, @validates for all applicable parameters
- Target ≤ 600 lines (or more if needed for completeness)
- Use fully explanatory descriptions
- For complex algorithmic functions, include a brief explanation of the algorithm
""".format(level=level)

def get_verbosity_budget(level: int) -> Tuple[int, int]:
    """Get line and token budgets based on verbosity level."""
    # Scale linearly from minimal to comprehensive
    base_lines = 150
    base_tokens = 1500
    
    lines = base_lines + (level - 1) * 50  # 150 to 600 lines
    tokens = base_tokens + (level - 1) * 500  # 1500 to 6000 tokens
    
    return lines, tokens

def generate_source_cheatsheet(
    pkg_name: str,
    pkg_code: str,
    model: str,
    temperature: float,
    max_tokens: int,
    verbosity: int = 3
) -> str:
    """Generate v3.4 source format cheatsheet."""
    prompt_template, grammar, version = load_v34_config()
    
    # Get verbosity-specific instructions and budget
    verbosity_instructions = get_verbosity_instructions(verbosity)
    lines_budget, tokens_budget = get_verbosity_budget(verbosity)
    
    # Update the budget in the prompt based on verbosity
    prompt_template = prompt_template.replace("≤ 250 lines", f"≤ {lines_budget} lines")
    prompt_template = prompt_template.replace("≤ 2,500 tokens", f"≤ {tokens_budget} tokens")
    
    # Add verbosity instructions after the output contract section
    prompt_template = prompt_template.replace("**Cheatsheet size**", 
                                             f"{verbosity_instructions}\n**Cheatsheet size**")
    
    # Build prompt - handle format string issues
    try:
        full_prompt = prompt_template.format(pkg=pkg_name)
    except KeyError:
        # Fallback: just replace {pkg} manually
        full_prompt = prompt_template.replace("{pkg}", pkg_name)
    
    full_prompt += "\n\n" + grammar
    full_prompt += f"\n\n```r\n{pkg_code}\n```"
    
    print(f"⏳ Generating {version} source cheatsheet using {model}...", file=sys.stderr)
    
    # Call LLM
    try:
        response = litellm.completion(
            model=MODEL_ALIASES.get(model.lower(), model),
            messages=[{"role": "user", "content": full_prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        
        content = response.choices[0].message.content
        return content if content else ""
        
    except Exception as e:
        print(f"Error calling LLM: {e}", file=sys.stderr)
        return ""

def generate_enhanced_cheatsheet(
    pkg_name: str,
    pkg_info: Dict[str, Any],
    model: str,
    temperature: float,
    max_tokens: int,
    verbosity: int = 3
) -> str:
    """Generate v3.4 source format cheatsheet with enhanced information."""
    prompt_template, grammar, version = load_v34_config()
    
    # Get verbosity-specific instructions and budget
    verbosity_instructions = get_verbosity_instructions(verbosity)
    lines_budget, tokens_budget = get_verbosity_budget(verbosity)
    
    # Update the budget in the prompt based on verbosity
    prompt_template = prompt_template.replace("≤ 250 lines", f"≤ {lines_budget} lines")
    prompt_template = prompt_template.replace("≤ 2,500 tokens", f"≤ {tokens_budget} tokens")
    
    # Add verbosity instructions after the output contract section
    prompt_template = prompt_template.replace("**Cheatsheet size**", 
                                             f"{verbosity_instructions}\n**Cheatsheet size**")
    
    # Build prompt with enhanced context
    try:
        full_prompt = prompt_template.format(pkg=pkg_name)
    except KeyError:
        full_prompt = prompt_template.replace("{pkg}", pkg_name)
    
    # Add grammar
    full_prompt += "\n\n" + grammar
    
    # Add enhanced context sections
    full_prompt += "\n\n## Package Context:\n"
    
    # Add NAMESPACE exports
    if pkg_info['namespace_exports']:
        full_prompt += "\n### Authoritative Exports (from NAMESPACE):\n"
        exports = pkg_info['namespace_exports']
        if exports['functions']:
            full_prompt += f"Functions: {', '.join(exports['functions'][:20])}\n"
        if exports['S3methods']:
            full_prompt += f"S3 Methods: {', '.join(exports['S3methods'][:10])}\n"
        if exports['S4classes']:
            full_prompt += f"S4 Classes: {', '.join(exports['S4classes'][:10])}\n"
    
    # Add detected patterns
    if pkg_info['enums']:
        full_prompt += "\n### Detected Enum Constraints:\n"
        for param, values in list(pkg_info['enums'].items())[:10]:
            full_prompt += f"- {param}: {values}\n"
    
    if pkg_info['ranges']:
        full_prompt += "\n### Detected Range Constraints:\n"
        for param, (min_val, max_val) in list(pkg_info['ranges'].items())[:10]:
            full_prompt += f"- {param}: [{min_val}..{max_val}]\n"
    
    if pkg_info['side_effects']:
        full_prompt += f"\n### Detected Side Effects: {', '.join(pkg_info['side_effects'])}\n"
    
    # Add package code
    full_prompt += f"\n\n## Package Code:\n```r\n{pkg_info['code']}\n```"
    
    # Add budget reminder
    full_prompt += "\n\nREMEMBER: Target ≤250 lines or ≤2,500 tokens. Prioritize core user-facing functions."
    
    print(f"⏳ Generating enhanced {version} cheatsheet using {model}...", file=sys.stderr)
    
    # Call LLM
    try:
        response = litellm.completion(
            model=MODEL_ALIASES.get(model.lower(), model),
            messages=[{"role": "user", "content": full_prompt}],
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )
        
        content = response.choices[0].message.content
        return content if content else ""
        
    except Exception as e:
        print(f"Error calling LLM: {e}", file=sys.stderr)
        return ""

def add_coverage_footer(source_dsl: str, pkg_info: Dict[str, Any]) -> str:
    """Add coverage statistics to the footer if not already present."""
    if "Coverage:" in source_dsl:
        return source_dsl  # Already has coverage
    
    # Count total exports
    exports = pkg_info.get('namespace_exports', {})
    total_exports = (
        len(exports.get('functions', [])) +
        len(exports.get('S3methods', [])) +
        len(exports.get('S4methods', [])) +
        len(exports.get('S4classes', []))
    )
    
    # Count documented exports (simple heuristic: count @f, @s3g, etc.)
    documented = 0
    for sigil in ['@f ', '@d ', '@x ', '@s3g ', '@s3m ', '@s3c ', '@s4g ', '@s4m ', '@s4c ', '@r6c ']:
        documented += source_dsl.count(sigil)
    
    # Add coverage to footer
    if "## Meta-Footer" in source_dsl:
        # Insert before the last line
        lines = source_dsl.split('\n')
        for i in range(len(lines) - 1, -1, -1):
            if lines[i].startswith('- Provenance:'):
                lines.insert(i, f"- Coverage: {documented} / {total_exports} exports documented")
                break
        return '\n'.join(lines)
    else:
        # Add footer if missing
        footer = f"\n\n---\n## Meta-Footer\n"
        footer += f"- Coverage: {documented} / {total_exports} exports documented\n"
        footer += f"- Provenance: exports[NAMESPACE], enums[match.arg/switch], constraints[assertions/checks]\n"
        return source_dsl + footer

def compile_to_compressed(
    source_dsl: str,
    config: CompilationConfigV33
) -> str:
    """Compile source DSL to compressed format."""
    compiler = DSLCompiler(config)
    return compiler.compile(source_dsl)

# ---------- 4. CLI -----------------------------------------

def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Generate Micro-DSL v3.4 cheatsheet with semantic enhancements",
        epilog="v3.4 features: Constrained types, structured schemas, semantic annotations. Supports GitHub repos!"
    )
    
    p.add_argument("pkg_path", type=str,
                   help="Path to R package root or GitHub URL (e.g., owner/repo, https://github.com/owner/repo)")
    
    # Output format
    p.add_argument("--format", choices=["source", "compiled", "both"],
                   default="source",
                   help="Output format (default: source)")
    
    # Model selection
    p.add_argument("--model", default="gemini-2.5-pro",
                   help="LLM model or alias")
    
    # Generation parameters
    p.add_argument("--temperature", type=float, default=0.2)
    p.add_argument("--max-tokens", type=int, default=16384)
    p.add_argument("--max-files", type=int, default=50)
    
    # Output files
    p.add_argument("--outfile", help="Output file (default: PKG_cheatsheet.md)")
    p.add_argument("--compiled-outfile", help="Compiled output file")
    
    # Compilation options
    p.add_argument("--dialect", choices=["auto", "ascii", "unicode"],
                   default="auto", help="Compilation dialect")
    p.add_argument("--compression", choices=["minimal", "normal", "max"],
                   default="normal", help="Compression level")
    p.add_argument("--probe-model", help="Model to probe for Unicode support")
    
    # Backward compatibility
    p.add_argument("--use-v33", action="store_true",
                   help="Use v3.3 format instead of v3.4")
    p.add_argument("--use-v32", action="store_true",
                   help="Use v3.2 format instead of v3.4")
    
    # Grammar inclusion
    p.add_argument("--no-grammar", action="store_true",
                   help="Exclude the Micro-DSL grammar from the output file")
    
    # Verbosity control
    p.add_argument("--verbosity", type=int, default=3,
                   choices=range(1, 11), metavar="{1-10}",
                   help="Detail level (1=minimal, 3=default, 10=comprehensive)")
    
    return p.parse_args(argv)

def main(argv: List[str] | None = None) -> None:
    # Load environment
    dotenv_path = CONFIG_DIR / ".env"
    if dotenv_path.exists():
        load_dotenv(dotenv_path=dotenv_path)
    else:
        load_dotenv()
        
    args = parse_args(argv or sys.argv[1:])
    
    # Track if we cloned a repo (for cleanup)
    cloned_repo_path = None
    
    try:
        # Check if input is a GitHub URL
        if is_github_url(args.pkg_path):
            # Parse GitHub URL
            try:
                owner, repo, branch = parse_github_url(args.pkg_path)
            except ValueError as e:
                sys.exit(f"Error: {e}")
            
            # Clone repository
            try:
                cloned_repo_path = clone_github_repo(owner, repo, branch)
                pkg_path = find_r_package_in_repo(cloned_repo_path)
            except (RuntimeError, FileNotFoundError) as e:
                sys.exit(f"Error: {e}")
        else:
            # Local path
            pkg_path = pathlib.Path(args.pkg_path).expanduser().resolve()
            if not pkg_path.exists():
                sys.exit(f"Error: {pkg_path} does not exist")
                
            if not (pkg_path / "DESCRIPTION").exists():
                sys.exit(f"Error: {pkg_path} does not appear to be an R package")
        
        # Get package info
        pkg_name, pkg_version = read_description(pkg_path)
        print(f"Info: Processing package '{pkg_name}' v{pkg_version}", file=sys.stderr)
    
        # Check if using older version
        if args.use_v32 or args.use_v33:
            print("Warning: v3.2/v3.3 modules not available, using v3.4 instead", file=sys.stderr)
        
        # Gather enhanced package information
        pkg_info = gather_enhanced_package_info(pkg_path, args.max_files)
        
        # Adjust max_tokens based on verbosity if not explicitly set
        max_tokens = args.max_tokens
        if args.max_tokens == 16384:  # Default value
            _, tokens_budget = get_verbosity_budget(args.verbosity)
            max_tokens = min(tokens_budget * 2, 32768)  # Give LLM room but cap at 32k
        
        # Generate source format cheatsheet with enhanced info
        source_dsl = generate_enhanced_cheatsheet(
            pkg_name, pkg_info, args.model,
            args.temperature, max_tokens, args.verbosity
        )
        
        if not source_dsl:
            sys.exit("Error: Failed to generate cheatsheet")
        
        # Add coverage statistics to footer
        source_dsl = add_coverage_footer(source_dsl, pkg_info)
            
        # Determine output files
        base_name = args.outfile if args.outfile else f"{pkg_name}_cheatsheet_v3.4"
        base_path = pathlib.Path(base_name).expanduser().resolve()
        
        if args.format in ["source", "both"]:
            # Save source format
            source_path = base_path.with_suffix('.md')
            
            # Conditionally add grammar as header for context
            if args.no_grammar:
                full_content = source_dsl
                print(f"✅ {load_v34_config()[2]} source cheatsheet saved to {source_path}", file=sys.stderr)
            else:
                _, grammar, version = load_v34_config()
                full_content = grammar + "\n\n---\n\n" + source_dsl
                print(f"✅ {version} source cheatsheet (with grammar) saved to {source_path}", file=sys.stderr)
            
            source_path.write_text(full_content)
            
        if args.format in ["compiled", "both"]:
            # Compile to compressed format
            config = CompilationConfigV33(
                dialect=args.dialect,
                compression=args.compression,
                probe_model=args.probe_model or args.model
            )
            
            print(f"⚙️  Compiling to compressed format...", file=sys.stderr)
            compiled_dsl = compile_to_compressed(source_dsl, config)
            
            # Save compiled format
            if args.compiled_outfile:
                compiled_path = pathlib.Path(args.compiled_outfile).expanduser().resolve()
            else:
                suffix = f"_compiled_{config.dialect}.dsl"
                compiled_path = base_path.with_name(base_path.stem + suffix)
                
            compiled_path.write_text(compiled_dsl)
            print(f"✅ Compiled DSL saved to {compiled_path}", file=sys.stderr)
            print(f"   Dialect: {config.dialect}, Compression: {config.compression}", file=sys.stderr)
            
            # Show compression stats
            source_size = len(source_dsl)
            compiled_size = len(compiled_dsl)
            ratio = (1 - compiled_size / source_size) * 100
            print(f"   Compression: {source_size} → {compiled_size} chars ({ratio:.1f}% reduction)", file=sys.stderr)
            
            # Show semantic features used
            if '@' in compiled_dsl:
                print(f"   Semantic annotations: ✓", file=sys.stderr)
            if '⟨' in compiled_dsl or '[' in compiled_dsl:
                print(f"   Constrained types: ✓", file=sys.stderr)
            if '{' in compiled_dsl:
                print(f"   Structured schemas: ✓", file=sys.stderr)
    
    finally:
        # Clean up cloned repository if needed
        if cloned_repo_path:
            temp_dir = cloned_repo_path.parent
            print(f"🧹 Cleaning up temporary directory...", file=sys.stderr)
            shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    main()