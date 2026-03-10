import torch
import torchvision
from torchvision import transforms
from torchvision.models.detection import maskrcnn_resnet50_fpn
from torch.utils.data import Dataset, DataLoader
import numpy as np
from PIL import Image
import os


class PoolDetector:
    """Detector de piscinas basado en Mask R-CNN."""
    
    def __init__(self, num_classes=2):  # background + pool
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = self._create_model(num_classes)
        self.model.to(self.device)
        
    def _create_model(self, num_classes):
        """Crear modelo Mask R-CNN"""
        model = maskrcnn_resnet50_fpn(pretrained=True)
        
        # Reemplazar el clasificador
        in_features = model.roi_heads.box_predictor.cls_score.in_features
        model.roi_heads.box_predictor = torchvision.models.detection.faster_rcnn.FastRCNNPredictor(
            in_features, num_classes
        )
        
        # Reemplazar el predictor de máscaras
        in_features_mask = model.roi_heads.mask_predictor.conv5_mask.in_channels
        hidden_layer = 256
        model.roi_heads.mask_predictor = torchvision.models.detection.mask_rcnn.MaskRCNNPredictor(
            in_features_mask, hidden_layer, num_classes
        )
        
        return model
    
    def train(self, train_dataset, val_dataset=None, num_epochs=10, lr=0.005):
        """Entrenar el modelo"""
        
        def collate_fn(batch):
            return tuple(zip(*batch))
        
        train_loader = DataLoader(
            train_dataset, 
            batch_size=2, 
            shuffle=True, 
            collate_fn=collate_fn
        )
        
        # Optimizador
        params = [p for p in self.model.parameters() if p.requires_grad]
        optimizer = torch.optim.SGD(params, lr=lr, momentum=0.9, weight_decay=0.0005)
        lr_scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=3, gamma=0.1)
        
        self.model.train()
        
        for epoch in range(num_epochs):
            epoch_loss = 0
            for i, (images, targets) in enumerate(train_loader):
                images = list(image.to(self.device) for image in images)
                targets = [{k: v.to(self.device) for k, v in t.items()} for t in targets]
                
                loss_dict = self.model(images, targets)
                losses = sum(loss for loss in loss_dict.values())
                
                optimizer.zero_grad()
                losses.backward()
                optimizer.step()
                
                epoch_loss += losses.item()
                
                if i % 10 == 0:
                    print(f'Epoch {epoch+1}/{num_epochs}, Batch {i}, Loss: {losses.item():.4f}')
            
            lr_scheduler.step()
            print(f'Epoch {epoch+1} completed. Average loss: {epoch_loss/len(train_loader):.4f}')
    
    def save_model(self, path):
        """Guardar modelo entrenado"""
        torch.save(self.model.state_dict(), path)
        print(f"Modelo guardado en: {path}")
    
    def load_model(self, path):
        """Cargar modelo entrenado"""
        self.model.load_state_dict(torch.load(path, map_location=self.device))
        self.model.eval()
        print(f"Modelo cargado desde: {path}")
    
    def detect_pools(self, image, confidence_threshold=0.5):
        """Detectar piscinas en una imagen"""
        self.model.eval()
        
        # Preprocesar imagen
        if isinstance(image, np.ndarray):
            image_tensor = transforms.ToTensor()(image).unsqueeze(0).to(self.device)
        else:
            image_tensor = transforms.ToTensor()(np.array(image)).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            predictions = self.model(image_tensor)
        
        # Filtrar predicciones por confianza
        pred = predictions[0]
        keep = pred['scores'] > confidence_threshold
        
        boxes = pred['boxes'][keep].cpu().numpy()
        scores = pred['scores'][keep].cpu().numpy()
        masks = pred['masks'][keep].cpu().numpy()
        
        return boxes, scores, masks

